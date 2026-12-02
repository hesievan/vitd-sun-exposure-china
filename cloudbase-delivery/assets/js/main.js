import { searchCity, getForecast, getBatchForecast } from './api.js';
import { CITIES, findPreset } from './cities.js';
import { MAP_GRID } from './map-grid.js';
import { renderMap, drawCityLabels, CITY_LABELS, LEGEND } from './map.js';
import {
  recommend,
  peakUvi,
  bestWindow,
  combineHourlyUvi,
  formatMinutes,
  ageBand,
  SKIN_FACTORS,
} from './model.js';

const $ = (id) => document.getElementById(id);

const form = $('query-form');
const cityInput = $('city-input');
const cityResults = $('city-results');
const ageInput = $('age-input');
const skinSelect = $('skin-select');
const bmiGroup = $('bmi-group');
const doseGroup = $('dose-group');
const resultContent = $('result-content');
const locationLabel = $('location-label');

let activeBmi = 'normal';
let activeDose = 400;
let activeRequest = null;
let placeSearchPromise = null;

/** 首次输入时才加载约 190KB 的全国行政区划索引，不拖慢首屏。 */
function loadPlaceSearch() {
  if (!placeSearchPromise) placeSearchPromise = import('./place-search.js');
  return placeSearchPromise;
}

const HTML_ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const BMI_HINTS = {
  under: 'BMI <18.5 · 剂量倍数 ×1.0',
  normal: 'BMI 18.5–23.9 · 剂量倍数 ×1.0',
  over: 'BMI 24–27.9 · 剂量倍数 ×1.5',
  obese: 'BMI 28–29.9 · 剂量倍数 ×2.0',
  severe: 'BMI ≥30 · 剂量倍数 ×2.5',
};

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => HTML_ESCAPES[char]);
}

function weatherText(code) {
  const n = Number(code);
  if (n === 0) return '晴';
  if (n === 1 || n === 2) return '多云';
  if (n === 3) return '阴';
  if (n === 45 || n === 48) return '雾';
  if (n >= 51 && n <= 57) return '毛毛雨';
  if (n >= 61 && n <= 67) return '雨';
  if (n >= 71 && n <= 77) return '雪';
  if (n >= 80 && n <= 82) return '阵雨';
  if (n === 85 || n === 86) return '阵雪';
  if (n >= 95) return '雷阵雨';
  return '—';
}

function uviLevel(uvi) {
  if (uvi < 3) return '低';
  if (uvi < 6) return '中等';
  if (uvi < 8) return '高';
  if (uvi < 11) return '很高';
  return '极高';
}

function updateHints() {
  const band = ageBand(Number(ageInput.value));
  $('age-hint').textContent = `${band.label} · 皮肤合成系数 ×${band.factor.toFixed(1)}`;
  const skin = skinSelect.value;
  $('skin-hint').textContent = `${skin} 型 · 时长系数 ×${SKIN_FACTORS[skin].toFixed(2)}`;
  $('bmi-hint').textContent = BMI_HINTS[activeBmi];
}

function setActiveButton(group, button) {
  group.querySelectorAll('button').forEach((item) => {
    item.classList.toggle('active', item === button);
  });
}

function setLocation(location) {
  cityInput.value = location.name;
  locationLabel.textContent = location.name;
  cityResults.hidden = true;
  cityResults.innerHTML = '';
}

function showLoading(message) {
  resultContent.innerHTML = `<div class="empty-state"><p>${escapeHtml(message)}</p></div>`;
}

function showError(message) {
  resultContent.innerHTML = `<div class="error-box"><strong>查询失败</strong><p>${escapeHtml(message)}</p></div>`;
}

function renderPlaceChoices(items) {
  cityResults.innerHTML = '';
  items.forEach((item) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = item.label;
    button.addEventListener('click', () => {
      const location = { name: item.name, lat: item.lat, lon: item.lon };
      setLocation(location);
      runQuery(location);
    });
    cityResults.appendChild(button);
  });
  cityResults.hidden = false;
}

function geocodeChoices(results) {
  return results.map((item) => ({
    name: item.name,
    lat: item.latitude,
    lon: item.longitude,
    label: `${item.name}${item.admin1 ? ` · ${item.admin1}` : ''}`,
  }));
}

async function runQuery(location) {
  showLoading('正在获取实时 UV 与天气…');
  if (activeRequest) activeRequest.abort();
  activeRequest = new AbortController();
  try {
    const data = await getForecast(location.lat, location.lon, activeRequest.signal);
    renderResult(location, data);
  } catch (error) {
    if (error.name === 'AbortError') return;
    showError(error.message || '天气数据获取失败，请稍后重试。');
  }
}

function renderResult(location, data) {
  const hourly = data.hourly ?? {};
  const daily = data.daily ?? {};
  const combined = combineHourlyUvi(hourly);
  const peak = peakUvi(hourly);
  const window = bestWindow(hourly);
  const age = Math.min(120, Math.max(1, Number(ageInput.value) || 30));
  const skinType = skinSelect.value;
  const result = recommend({
    uvi: peak.value,
    doseIu: activeDose,
    skinType,
    age,
    bmiKey: activeBmi,
  });

  const offset = Number(data.utc_offset_seconds) || 0;
  const currentHour = String(new Date(Date.now() + offset * 1000).getUTCHours()).padStart(2, '0');
  let index = (hourly.time ?? []).findIndex(
    (time) => typeof time === 'string' && time.slice(11, 13) === currentHour,
  );
  if (index < 0) index = peak.index >= 0 ? peak.index : 0;

  const currentUv = Number.isFinite(hourly.uv_index?.[index]) ? hourly.uv_index[index].toFixed(1) : '—';
  const currentClear = Number.isFinite(hourly.uv_index_clear_sky?.[index])
    ? hourly.uv_index_clear_sky[index].toFixed(1)
    : '—';
  const cloud = Number.isFinite(hourly.cloud_cover?.[index]) ? `${hourly.cloud_cover[index]}%` : '—';
  const temp = Number.isFinite(hourly.temperature_2m?.[index]) ? `${hourly.temperature_2m[index]}°C` : '—';
  const weather = weatherText(hourly.weather_code?.[index]);
  const clearPeak = (hourly.uv_index_clear_sky ?? []).reduce(
    (max, value) => (Number.isFinite(value) ? Math.max(max, value) : max),
    0,
  );
  const dateText = (daily.time?.[0] ?? hourly.time?.[0] ?? '').slice(0, 10) || '今日';
  const band = ageBand(age);

  if (!result.valid) {
    resultContent.innerHTML = `
      <div class="result-summary">
        <div class="big-number" style="font-size:44px">当前无有效日照</div>
      </div>
      <p class="muted">${escapeHtml(dateText)} · ${escapeHtml(location.name)}：今日 UV 为 0，通常出现在夜间或极夜地区，无法靠日晒合成维生素 D。</p>
      <div class="disclaimer">结果为估算量级，仅供参考，不构成医疗建议。</div>`;
    return;
  }

  const scale = Math.max(1, peak.value);
  const bars = combined.map((value, i) => {
    const height = Math.round(Math.min(100, (value / scale) * 100));
    const hot = window && i >= window.startIndex && i <= window.endIndex ? ' hot' : '';
    const actual = Number.isFinite(hourly.uv_index?.[i]) ? hourly.uv_index[i].toFixed(1) : '—';
    const clear = Number.isFinite(hourly.uv_index_clear_sky?.[i])
      ? hourly.uv_index_clear_sky[i].toFixed(1)
      : '—';
    const time = String(hourly.time?.[i] ?? '').slice(11, 16);
    return `<div class="uv-bar${hot}" style="--h:${height}%" title="${time}　实际 ${actual} / 晴空 ${clear}"></div>`;
  }).join('');

  const windowHtml = window
    ? `<div class="window-card">
         <span class="kicker">今日最佳晒太阳时段</span>
         <strong>${escapeHtml(window.start)} – ${escapeHtml(window.end)}</strong>
         <span class="sub">UV 峰值出现在 ${escapeHtml(window.peak)}</span>
       </div>`
    : `<div class="window-card"><span class="kicker">今日最佳晒太阳时段</span><strong>今日无有效日照时段</strong></div>`;

  const guardrailHtml = result.guardrail
    ? `<div class="guardrail">
         <strong>单次日晒难以达到该目标</strong>
         按公式计算约为 ${formatMinutes(result.minutes)} 分钟，已超过 90 分钟且线性外推会明显高估实际合成量。建议口服补充剂并检测血清 25(OH)D；下方分钟数仅作量级参考。
       </div>`
    : '';

  const doseText = result.obesityFactor === 1
    ? `${result.doseIu} IU`
    : `${result.doseIu} IU × 体型 ${result.obesityFactor.toFixed(1)} = ${result.effectiveDose} IU`;

  resultContent.innerHTML = `
    <div class="result-summary">
      <div class="big-number">${formatMinutes(result.minutes)}<span>分钟</span></div>
      <p class="summary-caption">${escapeHtml(dateText)} · 正午峰值 UV ${peak.value.toFixed(1)}（${uviLevel(peak.value)}）</p>
    </div>
    ${windowHtml}
    <div class="uv-strip-wrap">
      <div class="strip-head"><span>逐小时实际 UV（晴空值仅作参考）</span><span>橙色为最佳时段</span></div>
      <div class="uv-strip">${bars}</div>
      <div class="strip-axis"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>23:00</span></div>
    </div>
    <div class="fact-grid">
      <div class="fact"><span class="k">当前 UV</span><span class="v">${currentUv}</span></div>
      <div class="fact"><span class="k">当前晴空 UV（参考）</span><span class="v">${currentClear}</span></div>
      <div class="fact"><span class="k">晴空峰值（参考）</span><span class="v">${clearPeak.toFixed(1)}</span></div>
      <div class="fact"><span class="k">云量</span><span class="v">${cloud}</span></div>
      <div class="fact"><span class="k">气温</span><span class="v">${temp}</span></div>
      <div class="fact"><span class="k">天气</span><span class="v">${weather}</span></div>
    </div>
    <div class="breakdown">
      <h3>这个数字怎么来的</h3>
      <div class="breakdown-row"><span>基准时长（400 IU / III–IV 型 / 青年 / 正常体重）</span><span>${formatMinutes(result.baselineMinutes)} min</span></div>
      <div class="breakdown-row"><span>目标剂量</span><span>${doseText}</span></div>
      <div class="breakdown-row"><span>肤色</span><span>${skinType} 型 ×${result.skinFactor.toFixed(2)}</span></div>
      <div class="breakdown-row"><span>年龄</span><span>${band.label} ×${result.ageFactor.toFixed(1)}</span></div>
      <div class="breakdown-row total"><span>推荐时长</span><span>${formatMinutes(result.minutes)} min</span></div>
    </div>
    ${guardrailHtml}
    <div class="disclaimer">
      推荐时长只依据当天实际预报 UV，晴空值仅作参考、不参与计算。结果为估算量级，仅供科普参考，不构成医疗建议；系数来自小样本、离体皮肤或口服剂量外推，未考虑防晒、衣物遮挡、疾病与用药。
      若存在维生素 D 缺乏风险，请咨询医生并检测血清 25(OH)D。数据：Open-Meteo；方法：<a href="docs/MODEL.md">计算说明</a>。
    </div>`;
}

const optionFragments = document.createDocumentFragment();
CITIES.forEach((city) => {
  const option = document.createElement('option');
  option.value = city.name;
  option.label = city.province;
  optionFragments.appendChild(option);
});
$('city-options').appendChild(optionFragments);

bmiGroup.addEventListener('click', (event) => {
  const button = event.target.closest('button[data-bmi]');
  if (!button) return;
  activeBmi = button.dataset.bmi;
  setActiveButton(bmiGroup, button);
  updateHints();
});

doseGroup.addEventListener('click', (event) => {
  const button = event.target.closest('button[data-dose]');
  if (!button) return;
  activeDose = Number(button.dataset.dose);
  setActiveButton(doseGroup, button);
});

skinSelect.addEventListener('change', updateHints);
ageInput.addEventListener('input', updateHints);

let suggestTimer = null;
cityInput.addEventListener('input', () => {
  clearTimeout(suggestTimer);
  const query = cityInput.value.trim();
  if (query.length < 2) {
    cityResults.hidden = true;
    return;
  }
  suggestTimer = setTimeout(async () => {
    try {
      const { searchPlaces } = await loadPlaceSearch();
      const places = searchPlaces(query, 8);
      if (cityInput.value.trim() !== query) return;
      if (!places.length) {
        cityResults.hidden = true;
        return;
      }
      renderPlaceChoices(places.map((place) => ({
        ...place,
        label: `${place.name} · ${place.province}${place.city && place.city !== place.province ? ` ${place.city}` : ''}`,
      })));
    } catch {
      cityResults.hidden = true;
    }
  }, 150);
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const query = cityInput.value.trim();
  if (!query) {
    showError('请先输入城市名。');
    return;
  }

  const preset = findPreset(query);
  if (preset) {
    const location = { name: preset.name, lat: preset.lat, lon: preset.lon };
    setLocation(location);
    await runQuery(location);
    return;
  }

  try {
    const { searchPlaces, normalizePlaceName } = await loadPlaceSearch();
    const local = searchPlaces(query, 1);
    if (local.length && normalizePlaceName(local[0].name) === normalizePlaceName(query)) {
      const place = local[0];
      const location = { name: place.name, lat: place.lat, lon: place.lon };
      setLocation(location);
      await runQuery(location);
      return;
    }
  } catch {
    // 本地索引加载失败时退回在线地名服务
  }

  showLoading('正在查找地点…');
  try {
    const results = await searchCity(query);
    if (!results.length) {
      showError(`没有找到“${query}”，请输入县名或换一个地名试试。`);
      return;
    }
    if (results.length === 1) {
      const item = results[0];
      const location = { name: item.name, lat: item.latitude, lon: item.longitude };
      setLocation(location);
      await runQuery(location);
      return;
    }
    renderPlaceChoices(geocodeChoices(results));
    showLoading('找到多个地点，请在上方选择一个。');
  } catch (error) {
    showError(error.message || '地点查询失败，请稍后重试。');
  }
});

$('geo-btn').addEventListener('click', () => {
  if (!navigator.geolocation) {
    showError('当前浏览器不支持定位，请手动输入城市名。');
    return;
  }
  showLoading('正在获取当前位置…');
  navigator.geolocation.getCurrentPosition(
    (position) => {
      const location = {
        name: '我的位置',
        lat: position.coords.latitude,
        lon: position.coords.longitude,
      };
      setLocation(location);
      runQuery(location);
    },
    () => showError('定位失败，请手动输入城市名。'),
    { timeout: 10000 },
  );
});

// ---------- 全国地图视角 ----------
const mapCanvas = $('map-canvas');
const mapStatus = $('map-status');
const mapProgress = $('map-progress');
const mapProgressFill = $('map-progress-fill');
const mapProgressText = $('map-progress-text');
const mapDate = $('map-date');
let mapValues = null;
let mapRequest = null;

function renderLegend() {
  $('map-legend').innerHTML = LEGEND.map((item) => `
    <div class="legend-item">
      <div class="swatch" style="background:${item.color}"></div>
      <div class="label">${item.label}</div>
      <div class="minutes">${item.minutes}</div>
      <div class="uvi">${item.uvi}</div>
    </div>`).join('');
}

function paintMap() {
  if (!mapValues) return;
  const helper = renderMap(mapCanvas, MAP_GRID, mapValues);
  const ctx = mapCanvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cities = CITY_LABELS.map((name) => CITIES.find((city) => city.name === name)).filter(Boolean);
  drawCityLabels(ctx, cities, helper);
}

async function loadMap() {
  if (mapRequest) mapRequest.abort();
  mapRequest = new AbortController();
  mapStatus.hidden = true;
  mapProgress.hidden = false;
  mapProgressFill.style.width = '0%';
  mapProgressText.textContent = `正在获取 ${MAP_GRID.length} 个网格点的当日 UV…`;
  $('map-reload').disabled = true;
  try {
    const { values, date } = await getBatchForecast(MAP_GRID, {
      signal: mapRequest.signal,
      onProgress: (done, total) => {
        const pct = Math.round((done / total) * 100);
        mapProgressFill.style.width = `${pct}%`;
        mapProgressText.textContent = `已获取 ${done} / ${total} 个网格点（${pct}%）`;
      },
    });
    mapValues = values;
    mapDate.textContent = date || '今日';
    mapProgress.hidden = true;
    mapStatus.hidden = false;
    mapStatus.textContent = `已加载 ${values.length} 个网格点 · Open-Meteo 当日预报，分级按固定基准口径。`;
    paintMap();
  } catch (error) {
    if (error.name === 'AbortError') return;
    mapProgress.hidden = true;
    mapStatus.hidden = false;
    mapStatus.textContent = `加载失败：${error.message}。请稍后重试。`;
  } finally {
    $('map-reload').disabled = false;
  }
}

document.querySelectorAll('.view-tabs button').forEach((button) => {
  button.addEventListener('click', () => {
    document.querySelectorAll('.view-tabs button').forEach((item) => {
      item.classList.toggle('active', item === button);
    });
    const isMap = button.dataset.view === 'map';
    $('view-single').hidden = isMap;
    $('view-map').hidden = !isMap;
    if (isMap) {
      renderLegend();
      if (!mapValues) loadMap();
      else requestAnimationFrame(paintMap);
    }
  });
});

$('map-reload').addEventListener('click', loadMap);

let resizeTimer = null;
window.addEventListener('resize', () => {
  if ($('view-map').hidden || !mapValues) return;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(paintMap, 200);
});

renderLegend();
updateHints();
