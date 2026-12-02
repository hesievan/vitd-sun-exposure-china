/**
 * 全国地图渲染：Albers 等积圆锥投影 + IDW 插值 + Canvas 分级设色。
 * 与 scratch/render_dec_map.py 的投影和配色口径保持一致。
 */
import { MAP_BOUNDARY, MAP_PROVINCES } from './map-boundary.js';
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

const CITY_LABELS = [
  '拉萨', '乌鲁木齐', '西宁', '兰州', '西安', '成都', '昆明', '哈尔滨',
  '北京', '郑州', '上海', '武汉', '广州', '海口', '福州', '台北',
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

  const prepared = prepare(points, values);
  const { toCanvas } = makeTransform(prepared.bounds, width, height);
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

  ctx.strokeStyle = 'rgba(255,255,255,0.55)';
  ctx.lineWidth = 0.7;
  tracePath(ctx, MAP_PROVINCES, toCanvas);
  ctx.stroke();
  ctx.strokeStyle = '#1b2b3a';
  ctx.lineWidth = 1.4;
  tracePath(ctx, MAP_BOUNDARY, toCanvas);
  ctx.stroke();

  return {
    uviAt(lon, lat) {
      const [x, y] = project(lon, lat);
      return idw(prepared, x, y);
    },
    toCanvas,
  };
}

export function drawCityLabels(ctx, cities, helper) {
  ctx.font = '600 11px "PingFang SC", "Microsoft YaHei", sans-serif';
  ctx.textBaseline = 'middle';
  cities.forEach((city) => {
    const uvi = helper.uviAt(city.lon, city.lat);
    const k = kForUvi(uvi);
    const minutes = isAboveThreshold(uvi) && k !== null ? Math.round(k / uvi) : null;
    const text = minutes === null ? `${city.name} ✕` : `${city.name} ${minutes}′`;
    const [cx, cy] = helper.toCanvas(project(city.lon, city.lat));
    const w = ctx.measureText(text).width + 10;
    ctx.fillStyle = minutes === null ? 'rgba(255,240,242,0.92)' : 'rgba(255,255,255,0.88)';
    ctx.beginPath();
    ctx.roundRect(cx - w / 2, cy - 9, w, 18, 5);
    ctx.fill();
    ctx.strokeStyle = 'rgba(27,43,58,0.35)';
    ctx.lineWidth = 0.6;
    ctx.stroke();
    ctx.fillStyle = '#1b2b3a';
    ctx.textAlign = 'center';
    ctx.fillText(text, cx, cy);
  });
}

export { CITY_LABELS };
