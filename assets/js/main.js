import { searchCity, getForecast, getBatchForecast } from './api.js';
import { CITIES, findPreset } from './cities.js';
import { MAP_GRID } from './map-grid.js';
import { renderMap, drawCityLabels, CITY_LABELS, LEGEND } from './map.js';
import {
  recommend,
  peakUvi,
  bestWindow,
  combineHourlyUvi,
  synthesizingHours,
  formatMinutes,
  ageBand,
  SKIN_FACTORS,
  VITD_UVI_THRESHOLD,
  BODY_PARTS,
  DEFAULT_EXPOSED,
  exposurePct,
  exposureFactor,
  targetUnits,
  accumulateToTarget,
  sunburnMinutes,
} from './model.js';

const $ = (id) => document.getElementById(id);

const form = $('query-form');
const cityInput = $('city-input');
const cityResults = $('city-results');
const ageInput = $('age-input');
const skinSelect = $('skin-select');
const bmiGroup = $('bmi-group');
const doseGroup = $('dose-group');
const partGroup = $('part-group');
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

function exposedParts() {
  return [...partGroup.querySelectorAll('input:checked')].map((input) => input.value);
}

function updateExposureHint() {
  const keys = exposedParts();
  const pct = exposurePct(keys);
  const factor = exposureFactor(keys);
  const el = $('exposure-hint');
  if (factor === null) {
    el.textContent = '未勾选任何部位：皮肤完全遮蔽时无法通过日晒合成';
    return;
  }
  if (pct === 10) {
    el.textContent = `面部 + 双手 ≈ 10% 体表面积，为模型基准（因子 ×1.00）`;
    return;
  }
  const rel = factor < 1 ? `比基准短 ${Math.round((1 - factor) * 100)}%` : `比基准长 ${Math.round((factor - 1) * 100)}%`;
  el.textContent = `暴露约 ${pct}% 体表面积 · 因子 ×${factor.toFixed(2)} · ${rel}`;
}

function updateHints() {
  const band = ageBand(Number(ageInput.value));
  const minor = Number(ageInput.value) < 18;
  $('age-hint').textContent = minor
    ? `${band.label} · 皮肤合成系数 ×${band.factor.toFixed(2)} · 模型未针对未成年人校准`
    : `${band.label} · 皮肤合成系数 ×${band.factor.toFixed(2)}${band.factor > 1.3 ? '（保守上限）' : ''}`;
  const skin = skinSelect.value;
  $('skin-hint').textContent = `${skin} 型 · 时长系数 ×${SKIN_FACTORS[skin].toFixed(2)}`;
  $('bmi-hint').textContent = BMI_HINTS[activeBmi];
  updateExposureHint();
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
  showLoading('正在获取当日 UV 预报与天气…');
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
  const synthHours = synthesizingHours(hourly);
  const age = Math.min(120, Math.max(1, Number(ageInput.value) || 30));
  const skinType = skinSelect.value;
  const result = recommend({
    uvi: peak.value,
    doseIu: activeDose,
    skinType,
    age,
    bmiKey: activeBmi,
    exposed: exposedParts(),
  });

  const offset = Number(data.utc_offset_seconds) || 0;
  const localNow = new Date(Date.now() + offset * 1000);
  const currentHour = localNow.getUTCHours();
  const nowFraction = localNow.getUTCMinutes() / 60;
  const nowIndex = (hourly.time ?? []).findIndex(
    (time) => typeof time === 'string' && Number(time.slice(11, 13)) === currentHour,
  );
  let index = nowIndex;
  if (index < 0) index = peak.index >= 0 ? peak.index : 0;

  // 从「当前时刻」起累计 UV 剂量，而不是套用当日峰值。
  // 旧口径 answer = 峰值所需分钟数，在早晚会严重低估、在夜间则无法执行。
  const personal = {
    doseIu: activeDose, skinType, age, bmiKey: activeBmi, exposed: exposedParts(),
  };
  const target = targetUnits(personal);
  const fromNow = target === null || nowIndex < 0 ? null : accumulateToTarget(hourly, {
    startIndex: nowIndex, startFraction: nowFraction, target,
  });
  const fromBest = target === null || !window ? null : accumulateToTarget(hourly, {
    startIndex: window.startIndex, startFraction: 0, target,
  });
  const nowUvi = nowIndex >= 0 && Number.isFinite(hourly.uv_index?.[nowIndex])
    ? hourly.uv_index[nowIndex]
    : 0;
  const nowLabel = `${String(currentHour).padStart(2, '0')}:${String(localNow.getUTCMinutes()).padStart(2, '0')}`;
  // 不确定度按「实际晒太阳时的 UV 段」取；当前低于阈值时退回峰值段
  const refUvi = nowUvi >= VITD_UVI_THRESHOLD ? nowUvi : peak.value;
  const uncertainty = refUvi < 3 ? 1.8 : refUvi < 5 ? 1.5 : 1.3;
  const burnNow = sunburnMinutes(nowUvi, skinType);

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

  const scale = Math.max(1, peak.value);
  const bars = combined.map((value, i) => {
    const height = Math.round(Math.min(100, (value / scale) * 100));
    const hot = window && i >= window.startIndex && i <= window.endIndex ? ' hot' : '';
    const below = value > 0 && value < VITD_UVI_THRESHOLD ? ' below' : '';
    const actual = Number.isFinite(hourly.uv_index?.[i]) ? hourly.uv_index[i].toFixed(1) : '—';
    const clear = Number.isFinite(hourly.uv_index_clear_sky?.[i])
      ? hourly.uv_index_clear_sky[i].toFixed(1)
      : '—';
    const time = String(hourly.time?.[i] ?? '').slice(11, 16);
    const state = value >= VITD_UVI_THRESHOLD ? '可合成' : (value > 0 ? '低于阈值' : '无 UV');
    return `<div class="uv-bar${hot}${below}" style="--h:${height}%" title="${time}　实际 ${actual} / 晴空 ${clear}　${state}"></div>`;
  }).join('');

  // 阈值线在条形图中的高度百分比
  const thresholdLinePct = Math.min(100, (VITD_UVI_THRESHOLD / scale) * 100);
  const stripHtml = `
    <div class="uv-strip-wrap">
      <div class="strip-head"><span>逐小时预报 UV（晴空值仅作参考）</span><span>橙色为最佳时段，灰色为低于阈值</span></div>
      <div class="uv-strip">
        <div class="threshold-line" style="bottom:${thresholdLinePct}%">
          <span style="${thresholdLinePct > 80 ? 'top:4px;left:0' : 'bottom:4px;left:0'}">UVI ${VITD_UVI_THRESHOLD.toFixed(1)} 合成阈值</span>
        </div>
        ${bars}
      </div>
      <div class="strip-axis"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>23:00</span></div>
    </div>`;

  const factsHtml = `
    <div class="fact-grid">
      <div class="fact"><span class="k">当前 UV（预报）</span><span class="v">${currentUv}</span></div>
      <div class="fact"><span class="k">当前晴空 UV（参考）</span><span class="v">${currentClear}</span></div>
      <div class="fact"><span class="k">晴空峰值（参考）</span><span class="v">${clearPeak.toFixed(1)}</span></div>
      <div class="fact"><span class="k">云量</span><span class="v">${cloud}</span></div>
      <div class="fact"><span class="k">气温</span><span class="v">${temp}</span></div>
      <div class="fact"><span class="k">天气</span><span class="v">${weather}</span></div>
    </div>`;

  const synthHoursText = synthHours.length
    ? `今日共 ${synthHours.length} 小时 UV 达到合成阈值`
    : '今日没有任何小时达到合成阈值';

  // ---- 无法合成状态 ----
  if (!result.valid) {
    const reason = result.noExposure
      ? '未勾选任何暴露部位。皮肤完全被衣物遮蔽时，紫外线无法到达皮肤，不能通过日晒合成。'
      : peak.value <= 0
        ? '今日预报 UV 为 0（极夜或数据缺失）。'
        : `今日预报 UV 峰值仅 ${peak.value.toFixed(1)}，低于皮肤合成维生素 D 的阈值 UVI ${VITD_UVI_THRESHOLD.toFixed(1)}。低于该阈值时 UVB 被大气吸收，无论晒多久都几乎无法合成。`;
    const noWindowHtml = `<div class="window-card threshold-window">
         <span class="kicker">今日最佳晒太阳时段</span>
         <strong>无可用时段</strong>
         <span class="sub">今日没有任何小时达到合成阈值</span>
       </div>`;
    resultContent.innerHTML = `
      <div class="result-summary">
        <div class="big-number threshold-number">今日无法有效合成</div>
      </div>
      <p class="muted">${escapeHtml(dateText)} · ${escapeHtml(location.name)}：${reason}</p>
      ${noWindowHtml}
      ${stripHtml}
      ${factsHtml}
      <div class="guardrail threshold-guardrail">
        <strong>建议口服补充维生素 D</strong>
        ${result.noExposure ? '若条件允许，露出面部和双手即可恢复合成；否则请考虑补充剂。' : '日晒不是可行的合成途径。请咨询医生或检测血清 25(OH)D 后按需补充。'}
      </div>
      <div class="disclaimer">UV 为当日预报值，仅供参考，不构成医疗建议。</div>`;
    return;
  }

  // ---- 可合成状态 ----
  // 主答案：从当前时刻起累计所需时长；同时给出最佳时段口径作为对照。
  const upperFromNow = fromNow?.achievable ? fromNow.minutes * uncertainty : null;
  let summaryHtml;
  let captionHtml;
  if (fromNow?.achievable) {
    summaryHtml = `<div class="big-number">约 ${formatMinutes(fromNow.minutes)}–${formatMinutes(upperFromNow)}<span>分钟</span></div>`;
    captionHtml = `从现在 <strong>${nowLabel}</strong> 开始晒（当前 UV ${nowUvi.toFixed(1)}），预计 <strong>${fromNow.endLabel}</strong> 达到目标`;
  } else if (fromNow && fromNow.attained > 0) {
    summaryHtml = `<div class="big-number threshold-number">今日剩余日照不够</div>`;
    captionHtml = `从现在 ${nowLabel} 到日落，最多只能完成目标的约 <strong>${Math.round(fromNow.attained * 100)}%</strong>；可改到最佳时段、减少暴露部位目标，或选择补充剂`;
  } else if (fromNow) {
    summaryHtml = `<div class="big-number threshold-number">此刻起已无有效日晒</div>`;
    captionHtml = `当前 UV ${nowUvi.toFixed(1)} 低于合成阈值 ${VITD_UVI_THRESHOLD.toFixed(1)}，且今天后续时段不会回升到阈值以上`;
  } else {
    // 无法确定当地当前时刻（罕见）：退回最佳时段口径并明确标注
    summaryHtml = `<div class="big-number">约 ${formatMinutes(fromBest?.minutes)}<span>分钟</span></div>`;
    captionHtml = '无法确定当地当前时间，以下按今日最佳时段估算';
  }

  const bestMinutesHtml = fromBest?.achievable
    ? `<span class="sub">从该时段开始约需 <strong>${formatMinutes(fromBest.minutes)}–${formatMinutes(fromBest.minutes * uncertainty)}</strong> 分钟达到目标</span>`
    : '';
  const bestWindowHtml = window
    ? `<div class="window-card">
         <span class="kicker">今日最佳晒太阳时段</span>
         <strong>${escapeHtml(window.start)} – ${escapeHtml(window.end)}</strong>
         <span class="sub">UV 峰值出现在 ${escapeHtml(window.peak)} · 按「峰值 50% 且不低于阈值」划定，为启发式规则</span>
         ${bestMinutesHtml}
       </div>`
    : '';

  // 晒伤风险：与「需要晒多久」同等重要的安全信息，此前完全缺失。
  // 只在 UV 达到需要防护的水平（≥3）时给出具体分钟数；
  // 低 UV 下算出「几百分钟后晒伤」既无意义也会稀释警示。
  const burnUvi = nowUvi >= 3 ? nowUvi : (peak.value >= 3 ? peak.value : null);
  const burnReference = burnUvi ? sunburnMinutes(burnUvi, skinType) : null;
  const burnUviLabel = burnUvi === nowUvi ? `当前 UV ${nowUvi.toFixed(1)}` : `峰值 UV ${peak.value.toFixed(1)}`;
  const overBurn = fromNow?.achievable && nowUvi >= 3 && burnNow && fromNow.minutes > burnNow;
  const nearBurn = fromNow?.achievable && nowUvi >= 3 && burnNow && !overBurn && fromNow.minutes > burnNow * 0.8;
  const burnHtml = burnReference
    ? `<div class="guardrail${overBurn ? ' sunburn-over' : ''}">
         <strong>晒伤参考（与上面的时长同等重要）</strong>
         ${burnUviLabel} 下，${skinType} 型皮肤约 <strong>${formatMinutes(burnReference)} 分钟</strong>可能出现红斑（按最小红斑剂量 MED 估算，未计入晒黑适应、海拔与雪地/水面反射）。
         ${overBurn
           ? '<br><strong>上述推荐时长已超过该晒伤参考值，请不要一次晒完。</strong>可分多次进行、避开正午，或直接选择补充剂——延长日晒并不能无限提高维生素 D 合成。'
           : nearBurn
             ? '<br>推荐时长已接近该参考值，请注意皮肤反应，出现发红即停止。'
             : ''}
       </div>`
    : '';
  const guardrailHtml = result.guardrail
    ? `<div class="guardrail">
         <strong>单次日晒难以达到该目标</strong>
         按公式估算约 ${formatMinutes(result.minutes)}–${formatMinutes(result.upperMinutes)} 分钟，已超过 90 分钟，且线性外推会明显高估实际合成量。建议口服补充剂并检测血清 25(OH)D；该数字仅作量级参考。
       </div>`
    : '';

  const stackingHtml = result.stackingExceeded
    ? `<div class="notice">
         <strong>参数组合已超出模型的实证范围</strong>
         肤色 × 年龄 × 体型 × 暴露的总倍数为 ${result.stacking.toFixed(1)}×。没有任何研究测量过这些因子的乘积效应，连乘是建模假设而非实证结论。对于该组合，建议直接检测血清 25(OH)D，而非依赖日晒估算。
       </div>`
    : '';

  const minorHtml = result.minor
    ? `<div class="notice">
         <strong>未成年人提示</strong>
         本模型未针对儿童与青少年校准，其暴露面积、行为与合成效率与成人差异较大。请咨询儿科医生，婴幼儿通常建议直接补充维生素 D。
       </div>`
    : '';

  const ageNoteHtml = result.conservativeAge
    ? `<div class="notice">
         <strong>年龄系数采用保守上限</strong>
         65 岁以上取 ×4.0（教科书口径）。活体自然日光研究（Chalcraft 2020）报告约 ×2.0，另有 2024 年研究未发现显著差异。此处取保守值，使建议偏长而非偏短。
       </div>`
    : '';

  const doseText = result.obesityFactor === 1
    ? `${result.doseIu} IU`
    : `${result.doseIu} IU × 体型 ${result.obesityFactor.toFixed(1)} = ${result.effectiveDose} IU`;

  resultContent.innerHTML = `
    <div class="result-summary">
      ${summaryHtml}
      <p class="summary-caption">${captionHtml}</p>
      <p class="summary-caption muted">${escapeHtml(dateText)} · 预报峰值 UV ${peak.value.toFixed(1)}（${uviLevel(peak.value)}）· ${synthHoursText}</p>
    </div>
    ${bestWindowHtml}
    ${burnHtml}
    ${stripHtml}
    ${factsHtml}
    <div class="breakdown">
      <h3>这个数字怎么来的</h3>
      <div class="breakdown-row"><span>基准时长（400 IU / III–IV 型 / 青年 / 正常体重 / 10% 暴露）</span><span>${formatMinutes(result.baselineMinutes)} min</span></div>
      <div class="breakdown-row"><span>目标剂量</span><span>${doseText}</span></div>
      <div class="breakdown-row"><span>肤色</span><span>${skinType} 型 ×${result.skinFactor.toFixed(2)}</span></div>
      <div class="breakdown-row"><span>暴露面积</span><span>约 ${result.exposurePct}% 体表 ×${result.exposureFactor.toFixed(2)}</span></div>
      <div class="breakdown-row"><span>年龄</span><span>${band.label} ×${result.ageFactor.toFixed(2)}</span></div>
      <div class="breakdown-row"><span>不确定度上界（UV ${refUvi.toFixed(1)} 段）</span><span>×${uncertainty.toFixed(1)}</span></div>
      <div class="breakdown-row total"><span>对照：若在 UV 峰值时晒</span><span>${formatMinutes(result.minutes)}–${formatMinutes(result.upperMinutes)} min</span></div>
      <div class="breakdown-note">上表「峰值时长」只用于对照；上方主答案按逐小时 UV 累计，才是从当前时刻出发所需的实际时长。</div>
    </div>
    ${guardrailHtml}
    ${stackingHtml}
    ${minorHtml}
    ${ageNoteHtml}
    <div class="disclaimer">
      时长按<strong>逐小时预报 UV 从当前时刻累计</strong>得出，晴空值仅作参考、不参与计算；UV 为前一小时平均的预报值，云量变化可使实际值偏差 50% 以上。
      红斑加权 UVI 与维生素 D 合成的作用光谱并不相同，冬季、早晚与高纬度地区可能高估合成能力。
      估算区间的<strong>下界为模型值、偏乐观</strong>，上界更接近文献推算，安排日晒时建议参考上界。
      结果仅供科普参考，不构成医疗建议；系数来自小样本、离体皮肤或口服剂量外推，未考虑防晒与用药；暴露面积按勾选部位估算。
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

partGroup.addEventListener('change', updateHints);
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
let mapPoints = MAP_GRID;
let mapRequest = null;

function renderLegend() {
  $('map-legend').innerHTML = LEGEND.map((item) => `
    <div class="legend-item${item.hatched ? ' hatched' : ''}">
      <div class="swatch" style="background:${item.color}"></div>
      <div class="label">${item.label}</div>
      <div class="minutes">${item.minutes}</div>
      <div class="uvi">${item.uvi}</div>
    </div>`).join('');
}

function paintMap() {
  if (!mapValues) return;
  const helper = renderMap(mapCanvas, mapPoints, mapValues);
  const ctx = mapCanvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cities = CITY_LABELS.map((name) => CITIES.find((city) => city.name === name)).filter(Boolean);
  drawCityLabels(ctx, cities, helper);
}

const MAP_CACHE_PREFIX = 'vitd-map-v1-';
const STATIC_MAP_URL = 'data/uv-map.json';
/**
 * 网格精度档位（按点数区分，长度唯一）：
 *   964 = 1°（全量，未使用）
 *   482 = 2°（当前预计算与展示精度）
 *   241 = 4°（现场兜底，保护个人 API 额度）
 */
const GRID_TIERS = [
  MAP_GRID,
  MAP_GRID.filter((_, i) => i % 2 === 0),
  MAP_GRID.filter((_, i) => i % 4 === 0),
];
const COARSE_POINTS = GRID_TIERS[2];

function pointsForLength(length) {
  return GRID_TIERS.find((points) => points.length === length) || null;
}

function localDateKey() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function readMapCache(allowStale = false) {
  try {
    const raw = localStorage.getItem(MAP_CACHE_PREFIX + localDateKey());
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed.values)) return null;
    if (!allowStale && parsed.date && parsed.date !== localDateKey()) return null;
    const points = pointsForLength(parsed.values.length);
    if (!points) return null;
    return { ...parsed, points };
  } catch {
    return null;
  }
}

function writeMapCache(date, values) {
  try {
    localStorage.setItem(
      MAP_CACHE_PREFIX + localDateKey(),
      JSON.stringify({ date, values }),
    );
  } catch {
    // 隐私模式或配额不足时静默失败
  }
}

function applyMapValues(values, date, note, points = MAP_GRID) {
  mapValues = values;
  mapPoints = points;
  mapDate.textContent = date || '今日';
  mapProgress.hidden = true;
  mapStatus.hidden = false;
  mapStatus.textContent = note;
  paintMap();
}

/** CI 预计算好的静态数据：浏览器读它不消耗任何 Open-Meteo 额度。 */
async function loadStaticMap(signal) {
  const res = await fetch(STATIC_MAP_URL, { signal, cache: 'no-store' });
  if (!res.ok) throw new Error(`静态数据 HTTP ${res.status}`);
  const data = await res.json();
  if (!Array.isArray(data.values)) throw new Error('静态数据不完整');
  const points = pointsForLength(data.values.length);
  if (!points) throw new Error('静态数据长度不符');
  return { ...data, points };
}

function isFresh(date) {
  if (!date) return false;
  const now = new Date();
  const today = localDateKey();
  if (date === today) return true;
  // 允许跨天 1 天内，避免零点刚过就没有图
  const diff = (Date.now() - new Date(`${date}T00:00:00`).getTime()) / 86400000;
  return diff >= 0 && diff < 2;
}

/** force=true 时跳过本地缓存强制刷新。 */
async function loadMap(force = false) {
  if (!force) {
    const cached = readMapCache();
    if (cached) {
      applyMapValues(
        cached.values,
        cached.date,
        `已加载 ${cached.values.length} 个网格点 · 使用今日缓存（点「刷新地图」可更新）。`,
        cached.points,
      );
      return;
    }
  }

  if (mapRequest) mapRequest.abort();
  mapRequest = new AbortController();
  mapStatus.hidden = true;
  mapProgress.hidden = false;
  mapProgressFill.style.width = '0%';
  mapProgressText.textContent = '正在获取当日 UV 数据…';
  $('map-reload').disabled = true;

  // 1) 优先读 CI 预计算的静态数据（0 次 API 调用）
  try {
    mapProgressFill.style.width = '40%';
    const staticData = await loadStaticMap(mapRequest.signal);
    if (isFresh(staticData.date)) {
      mapProgressFill.style.width = '100%';
      writeMapCache(staticData.date, staticData.values);
      applyMapValues(
        staticData.values,
        staticData.date,
        `已加载 ${staticData.values.length} 个网格点 · 使用预计算数据（每 3 小时更新）。`,
        staticData.points,
      );
      return;
    }
  } catch (error) {
    if (error.name === 'AbortError') return;
    // 静态数据缺失时继续走兜底
  }

  // 2) 兜底：只用 1/4 网格现场请求，把额度消耗降到约 1/4
  try {
    mapProgressFill.style.width = '50%';
    mapProgressText.textContent = `正在获取 ${COARSE_POINTS.length} 个网格点的当日 UV…`;
    const { values, date } = await getBatchForecast(COARSE_POINTS, {
      signal: mapRequest.signal,
      onProgress: (done, total) => {
        const pct = 50 + Math.round((done / total) * 45);
        mapProgressFill.style.width = `${pct}%`;
        mapProgressText.textContent = `已获取 ${done} / ${total} 个网格点（${pct}%）`;
      },
    });
    mapProgressFill.style.width = '100%';
    writeMapCache(date, values);
    applyMapValues(
      values,
      date,
      `已加载 ${values.length} 个网格点（稀疏网格）· 静态数据不可用时的兜底。`,
      COARSE_POINTS,
    );
  } catch (error) {
    if (error.name === 'AbortError') return;
    const cached = readMapCache(true);
    if (cached) {
      applyMapValues(
        cached.values,
        cached.date,
        `联网更新失败（${error.message}），已回退到 ${cached.date} 的缓存数据。`,
        cached.points,
      );
      return;
    }
    mapProgress.hidden = true;
    mapStatus.hidden = false;
    mapStatus.textContent = `加载失败：${error.message}。下方仅显示地图框架；单点查询不受影响。`;
    const helper = renderMap(mapCanvas, MAP_GRID, null);
    const ctx = mapCanvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const cities = CITY_LABELS.map((name) => CITIES.find((city) => city.name === name)).filter(Boolean);
    drawCityLabels(ctx, cities, helper);
  } finally {
    $('map-reload').disabled = false;
  }
}

$('map-reload').addEventListener('click', () => loadMap(true));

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
      if (!mapValues) loadMap(false);
      else requestAnimationFrame(paintMap);
    }
  });
});

let resizeTimer = null;
window.addEventListener('resize', () => {
  if ($('view-map').hidden || !mapValues) return;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(paintMap, 200);
});

renderLegend();
updateHints();
