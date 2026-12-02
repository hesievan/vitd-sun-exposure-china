/**
 * 全国地图渲染：Albers 等积圆锥投影 + IDW 插值 + Canvas 分级设色。
 * 与 scratch/render_dec_map.py 的投影和配色口径保持一致。
 */
import { MAP_BOUNDARY, MAP_PROVINCES } from './map-boundary.js';
import { MAP_DASHLINE } from './map-dashline.js';
import { MAP_SOUTH_SEA, SOUTH_SEA_EXTENT } from './map-southsea.js';
import { kForUvi, VITD_UVI_THRESHOLD, isAboveThreshold } from './model.js';

const DEG = Math.PI / 180;
const LAT1 = 25 * DEG;
const LAT2 = 47 * DEG;
const LAT0 = 35 * DEG;
const LON0 = 105 * DEG;
const N_ALBERS = 0.5 * (Math.sin(LAT1) + Math.sin(LAT2));
const C_ALBERS = Math.cos(LAT1) ** 2 + 2 * N_ALBERS * Math.sin(LAT1);
const RHO0 = Math.sqrt(C_ALBERS - 2 * N_ALBERS * Math.sin(LAT0)) / N_ALBERS;
const EARTH_R = 6371;

export function project(lon, lat) {
  const theta = N_ALBERS * ((lon * DEG) - LON0);
  const rho = Math.sqrt(Math.max(C_ALBERS - 2 * N_ALBERS * Math.sin(lat * DEG), 1e-12)) / N_ALBERS;
  return [EARTH_R * rho * Math.sin(theta), EARTH_R * (RHO0 - rho * Math.cos(theta))];
}

/**
 * 固定基准口径的分级配色。UVI < 2.0 为「无法合成」区，用独立灰色斜纹图案区分，
 * 不再与「极难」共用深蓝。其余阈值与连续 K 的时长区间对应。
 */
export function colorForUvi(uvi) {
  if (uvi >= 7.2) return [192, 57, 43];
  if (uvi >= 5.0) return [230, 118, 42];
  if (uvi >= 4.1) return [242, 176, 61];
  if (uvi >= 3.0) return [121, 169, 139];
  if (uvi >= 2.4) return [143, 184, 212];
  if (uvi >= VITD_UVI_THRESHOLD) return [91, 131, 179];
  return [150, 150, 150];
}

export const LEGEND = [
  { label: '极易', minutes: '≤10′', uvi: 'UVI ≥ 7.2', color: '#c0392b' },
  { label: '容易', minutes: '10–16′', uvi: 'UVI 5–7.2', color: '#e6762a' },
  { label: '可行', minutes: '16–21′', uvi: 'UVI 4.1–5', color: '#f2b03d' },
  { label: '需坚持', minutes: '21–39′', uvi: 'UVI 3–4.1', color: '#79a98b' },
  { label: '困难', minutes: '39–52′', uvi: 'UVI 2.4–3', color: '#8fb8d4' },
  { label: '极难', minutes: '52–65′', uvi: 'UVI 2–2.4', color: '#5b83b3' },
  { label: '无法合成', minutes: 'UVB 不足', uvi: 'UVI < 2', color: '#969696', hatched: true },
];

function prepare(points, values) {
  const px = new Float64Array(points.length);
  const py = new Float64Array(points.length);
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  points.forEach(([lat, lon], i) => {
    const [x, y] = project(lon, lat);
    px[i] = x;
    py[i] = y;
    minX = Math.min(minX, x);
    maxX = Math.max(maxX, x);
    minY = Math.min(minY, y);
    maxY = Math.max(maxY, y);
  });
  return { px, py, values, bounds: { minX, maxX, minY, maxY } };
}

function idw(prepared, x, y, k = 6) {
  const { px, py, values } = prepared;
  const nearest = [];
  for (let i = 0; i < px.length; i += 1) {
    const d2 = (x - px[i]) ** 2 + (y - py[i]) ** 2;
    if (d2 < 1e-6) return values[i] ?? 0;
    if (nearest.length < k) {
      nearest.push({ d2, i });
      nearest.sort((a, b) => a.d2 - b.d2);
    } else if (d2 < nearest[k - 1].d2) {
      nearest[k - 1] = { d2, i };
      nearest.sort((a, b) => a.d2 - b.d2);
    }
  }
  let weighted = 0;
  let total = 0;
  nearest.forEach(({ d2, i }) => {
    const weight = 1 / d2;
    weighted += (values[i] ?? 0) * weight;
    total += weight;
  });
  return total > 0 ? weighted / total : 0;
}

function buildRaster(prepared, cols = 150, rows = 190) {
  const { bounds } = prepared;
  const padX = (bounds.maxX - bounds.minX) * 0.02;
  const padY = (bounds.maxY - bounds.minY) * 0.02;
  const x0 = bounds.minX - padX;
  const y0 = bounds.minY - padY;
  const dx = (bounds.maxX - bounds.minX + 2 * padX) / (cols - 1);
  const dy = (bounds.maxY - bounds.minY + 2 * padY) / (rows - 1);
  const data = new Uint8ClampedArray(cols * rows * 4);
  const below = new Uint8Array(cols * rows);
  for (let row = 0; row < rows; row += 1) {
    const y = y0 + (rows - 1 - row) * dy;
    for (let col = 0; col < cols; col += 1) {
      const x = x0 + col * dx;
      const uvi = idw(prepared, x, y);
      const [r, g, b] = colorForUvi(uvi);
      const idx = (row * cols + col) * 4;
      data[idx] = r;
      data[idx + 1] = g;
      data[idx + 2] = b;
      data[idx + 3] = 255;
      below[row * cols + col] = uvi < VITD_UVI_THRESHOLD ? 1 : 0;
    }
  }
  return { cols, rows, data, below, x0, y0, dx, dy };
}

/**
 * 无 UV 数据时用网格点范围计算投影。
 * 注意不能用国界范围：国界数据含南海岛屿（低至北纬 3.4°），
 * 会把主图纵向拉伸、并把岛屿画成游离线段。南海由右下角插图负责。
 */
function pointsBounds(points) {
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  points.forEach(([lat, lon]) => {
    const [x, y] = project(lon, lat);
    minX = Math.min(minX, x);
    maxX = Math.max(maxX, x);
    minY = Math.min(minY, y);
    maxY = Math.max(maxY, y);
  });
  return { minX, maxX, minY, maxY };
}

function makeTransform(bounds, width, height) {
  const pad = 18;
  const spanX = bounds.maxX - bounds.minX;
  const spanY = bounds.maxY - bounds.minY;
  const scale = Math.min((width - 2 * pad) / spanX, (height - 2 * pad) / spanY);
  const offsetX = (width - spanX * scale) / 2 - bounds.minX * scale;
  const offsetY = (height - spanY * scale) / 2 + bounds.maxY * scale;
  return {
    toCanvas: ([x, y]) => [x * scale + offsetX, offsetY - y * scale],
    scale,
  };
}

function tracePath(ctx, rings, toCanvas) {
  ctx.beginPath();
  rings.forEach((ring) => {
    ring.forEach(([lon, lat], i) => {
      const [x, y] = toCanvas(project(lon, lat));
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.closePath();
  });
}



/**
 * 生成斜纹遮罩：栅格中低于阈值的像素画为斜条纹，其余透明。
 * 直接读取 buildRaster 的 below 标记，不做二次插值。
 */
function buildHatchCanvas(raster) {
  const { cols, rows, below } = raster;
  const c = document.createElement('canvas');
  c.width = cols;
  c.height = rows;
  const g = c.getContext('2d');
  g.fillStyle = 'rgba(50,50,50,0.32)';
  for (let row = 0; row < rows; row += 1) {
    for (let col = 0; col < cols; col += 1) {
      if (!below[row * cols + col]) continue;
      // 6 像素周期的斜纹：(col + row) mod 6 落在前 2 格时着色
      if ((col + row) % 6 < 2) g.fillRect(col, row, 1, 1);
    }
  }
  return c;
}

/**
 * 城市标注优先级（靠前优先占位）。标注采用贪心避让：
 * 依次尝试 9 个候选位置，放不下就省略标签，保证互不遮挡。
 */

/** 在右下角绘制南海诸岛插图（十段线 + 岛屿）。返回其矩形，供标注避让。 */
function drawSouthSeaInset(ctx, width, height) {
  const w = 142;
  const h = 196;
  const margin = 14;
  const x = width - w - margin;
  const y = height - h - margin;

  ctx.save();
  // 背板
  ctx.fillStyle = 'rgba(255,255,255,0.97)';
  ctx.strokeStyle = '#1b2b3a';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, 6);
  ctx.fill();
  ctx.stroke();

  // 标题
  ctx.fillStyle = '#1b2b3a';
  ctx.font = '700 10px "PingFang SC", "Microsoft YaHei", sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('南海诸岛', x + w / 2, y + 12);

  // 内区裁剪 + 海面底色
  const pad = 7;
  const inner = { x: x + pad, y: y + 22, w: w - pad * 2, h: h - 30 };
  ctx.beginPath();
  ctx.rect(inner.x, inner.y, inner.w, inner.h);
  ctx.clip();
  ctx.fillStyle = '#e9f1f8';
  ctx.fillRect(inner.x, inner.y, inner.w, inner.h);

  // 等距圆柱投影到内区
  const [lon0, lat0, lon1, lat1] = SOUTH_SEA_EXTENT;
  const scale = Math.min(inner.w / (lon1 - lon0), inner.h / (lat1 - lat0));
  const ox = inner.x + (inner.w - (lon1 - lon0) * scale) / 2 - lon0 * scale;
  const oy = inner.y + (inner.h - (lat1 - lat0) * scale) / 2 + lat1 * scale;
  const toInset = ([lon, lat]) => [ox + lon * scale, oy - lat * scale];

  // 岛屿：面积过小者画成圆点，保证可见
  ctx.fillStyle = '#b9c9d8';
  ctx.strokeStyle = '#93a6b8';
  ctx.lineWidth = 0.45;
  MAP_SOUTH_SEA.forEach((ring) => {
    if (ring.length < 3) return;
    const pts = ring.map(([lon, lat]) => toInset([lon, lat]));
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
    if (span < 2.2) {
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
      const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
      ctx.beginPath();
      ctx.arc(cx, cy, 0.8, 0, Math.PI * 2);
      ctx.fill();
      return;
    }
    ctx.beginPath();
    pts.forEach(([px, py], i) => {
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  });

  // 十段线
  ctx.strokeStyle = '#c0392b';
  ctx.lineWidth = 1.5;
  ctx.lineCap = 'round';
  MAP_DASHLINE.forEach((seg) => {
    ctx.beginPath();
    seg.forEach(([lon, lat], i) => {
      const [px, py] = toInset([lon, lat]);
      if (i === 0) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
    ctx.stroke();
  });

  ctx.restore();
  return { x, y, w, h };
}

const CITY_LABELS = [
  '北京', '上海', '广州', '成都', '重庆', '西安', '武汉', '哈尔滨',
  '乌鲁木齐', '拉萨', '昆明', '兰州', '西宁', '郑州', '济南', '长沙',
  '贵阳', '大同', '沈阳', '长春', '呼和浩特', '太原', '石家庄', '南京',
  '杭州', '合肥', '南昌', '南宁', '海口', '福州', '台北', '银川',
  '天津', '青岛', '大连', '三亚',
];

/** 在 Canvas 上绘制全国等时长地图。返回用于城市标注的插值函数。 */
export function renderMap(canvas, points, values) {
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(600, Math.round(rect.width || 900));
  const height = Math.round(width * 0.62);
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);

  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = '#f4f7fb';
  ctx.fillRect(0, 0, width, height);

  const prepared = values ? prepare(points, values) : null;
  const bounds = prepared ? prepared.bounds : pointsBounds(points);
  const { toCanvas } = makeTransform(bounds, width, height);

  if (prepared) {
    const raster = buildRaster(prepared);
    ctx.save();
    tracePath(ctx, MAP_BOUNDARY, toCanvas);
    ctx.clip();
    const offscreen = document.createElement('canvas');
    offscreen.width = raster.cols;
    offscreen.height = raster.rows;
    offscreen.getContext('2d').putImageData(new ImageData(raster.data, raster.cols, raster.rows), 0, 0);
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(offscreen, 0, 0, width, height);
    // 在「无法合成」区叠加斜纹，避免与「极难」区混淆
    ctx.globalCompositeOperation = 'source-atop';
    const hatchCanvas = buildHatchCanvas(raster);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(hatchCanvas, 0, 0, width, height);
    ctx.imageSmoothingEnabled = true;
    ctx.globalCompositeOperation = 'source-over';
    ctx.restore();
  } else {
    // 数据不可用：画中性色骨架，保证地图、南海插图与城市点始终可见
    tracePath(ctx, MAP_BOUNDARY, toCanvas);
    ctx.fillStyle = '#e3ebf3';
    ctx.fill();
    ctx.strokeStyle = '#9fb0c0';
    ctx.lineWidth = 1;
    ctx.stroke();
  }

  ctx.strokeStyle = 'rgba(255,255,255,0.55)';
  ctx.lineWidth = 0.7;
  tracePath(ctx, MAP_PROVINCES, toCanvas);
  ctx.stroke();
  ctx.strokeStyle = '#1b2b3a';
  ctx.lineWidth = 1.4;
  tracePath(ctx, MAP_BOUNDARY, toCanvas);
  ctx.stroke();

  const insetRect = drawSouthSeaInset(ctx, width, height);

  return {
    dataAvailable: Boolean(prepared),
    uviAt(lon, lat) {
      if (!prepared) return Number.NaN;
      const [x, y] = project(lon, lat);
      return idw(prepared, x, y);
    },
    toCanvas,
    width,
    height,
    insetRect,
  };
}

function rectsOverlap(a, b, gap = 2) {
  return a.x < b.x + b.w + gap
    && a.x + a.w + gap > b.x
    && a.y < b.y + b.h + gap
    && a.y + a.h + gap > b.y;
}

/**
 * 绘制城市标注，贪心避让：每个城市依次尝试 9 个候选位置，
 * 取第一个不与已放置标签、地图边缘或南海插图重叠的位置；
 * 都放不下时省略标签（保留城市圆点），宁缺不遮。
 */
export function drawCityLabels(ctx, cities, helper) {
  const { width, height, insetRect } = helper;
  ctx.font = '600 10px "PingFang SC", "Microsoft YaHei", sans-serif';
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'center';

  const placed = insetRect ? [{ x: insetRect.x - 4, y: insetRect.y - 4, w: insetRect.w + 8, h: insetRect.h + 8 }] : [];
  const boxH = 16;

  cities.forEach((city) => {
    const uvi = helper.uviAt(city.lon, city.lat);
    const k = kForUvi(uvi);
    const minutes = isAboveThreshold(uvi) && k !== null ? Math.round(k / uvi) : null;
    const text = !helper.dataAvailable
      ? city.name
      : minutes === null ? `${city.name} ✕` : `${city.name} ${minutes}′`;
    const [cx, cy] = helper.toCanvas(project(city.lon, city.lat));
    if (cx < 6 || cx > width - 6 || cy < 6 || cy > height - 6) return;

    const boxW = ctx.measureText(text).width + 10;
    const gap = 7;
    const candidates = [
      [cx, cy],                        // 居中（压在点上）
      [cx + boxW / 2 + gap, cy],       // 右侧
      [cx - boxW / 2 - gap, cy],       // 左侧
      [cx, cy - boxH / 2 - gap],       // 上方
      [cx, cy + boxH / 2 + gap],       // 下方
      [cx + boxW / 2 + 4, cy - boxH - 3],
      [cx - boxW / 2 - 4, cy - boxH - 3],
      [cx + boxW / 2 + 4, cy + boxH + 3],
      [cx - boxW / 2 - 4, cy + boxH + 3],
    ];

    let chosen = null;
    for (const [lx, ly] of candidates) {
      const rect = { x: lx - boxW / 2, y: ly - boxH / 2, w: boxW, h: boxH };
      if (rect.x < 4 || rect.y < 4 || rect.x + rect.w > width - 4 || rect.y + rect.h > height - 4) continue;
      if (placed.some((other) => rectsOverlap(rect, other))) continue;
      chosen = { rect, lx, ly };
      break;
    }

    // 城市圆点始终绘制
    ctx.beginPath();
    ctx.arc(cx, cy, 2, 0, Math.PI * 2);
    ctx.fillStyle = '#1b2b3a';
    ctx.fill();

    if (!chosen) return;
    placed.push(chosen.rect);

    // 引线（标签偏离圆点时）
    const dx = chosen.lx - cx;
    const dy = chosen.ly - cy;
    if (Math.hypot(dx, dy) > 6) {
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(chosen.lx - Math.sign(dx) * Math.min(Math.abs(dx), 6), chosen.ly - Math.sign(dy) * Math.min(Math.abs(dy), 4));
      ctx.strokeStyle = 'rgba(27,43,58,0.45)';
      ctx.lineWidth = 0.6;
      ctx.stroke();
    }

    ctx.fillStyle = !helper.dataAvailable
      ? 'rgba(255,255,255,0.9)'
      : minutes === null ? 'rgba(255,240,242,0.94)' : 'rgba(255,255,255,0.9)';
    ctx.strokeStyle = 'rgba(27,43,58,0.35)';
    ctx.lineWidth = 0.6;
    ctx.beginPath();
    ctx.roundRect(chosen.rect.x, chosen.rect.y, boxW, boxH, 4);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = !helper.dataAvailable
      ? '#5d6b7a'
      : minutes === null ? '#8b2438' : '#1b2b3a';
    ctx.fillText(text, chosen.lx, chosen.ly);
  });
}

export { CITY_LABELS };
