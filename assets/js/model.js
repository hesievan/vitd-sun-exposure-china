/**
 * 纯计算模块：不依赖 DOM，可在浏览器中直接 import，也可在 Node 中单测。
 * 系数与文献依据见 docs/PARAMETER_PROPOSAL.md。
 */

export const SKIN_FACTORS = Object.freeze({
  I: 0.7,
  II: 0.85,
  III: 1.0,
  IV: 1.0,
  V: 2.5,
  VI: 4.0,
});

export const AGE_BANDS = Object.freeze([
  { key: 'u50', label: '<50 岁', max: 49, factor: 1.0 },
  { key: '50_64', label: '50–64 岁', max: 64, factor: 1.3 },
  { key: '65_79', label: '65–79 岁', max: 79, factor: 4.0 },
  { key: '80p', label: '≥80 岁', max: Infinity, factor: 4.0 },
]);

export const BMI_BANDS = Object.freeze([
  { key: 'under', label: '偏瘦', min: -Infinity, max: 18.5, factor: 1.0 },
  { key: 'normal', label: '正常', min: 18.5, max: 24, factor: 1.0 },
  { key: 'over', label: '超重', min: 24, max: 28, factor: 1.5 },
  { key: 'obese', label: '肥胖', min: 28, max: 30, factor: 2.0 },
  { key: 'severe', label: '重度肥胖', min: 30, max: Infinity, factor: 2.5 },
]);

export const DOSE_OPTIONS = Object.freeze([400, 600, 1000]);
export const GUARDRAIL_MINUTES = 90;

/** UVI 分段系数 K（分钟·UVI），来自文献校准的分段经验模型。 */
export function kForUvi(uvi) {
  if (!Number.isFinite(uvi) || uvi <= 0) return null;
  if (uvi >= 5) return 72;
  if (uvi >= 3) return 90;
  return 144;
}

export function skinFactor(phototype) {
  return SKIN_FACTORS[phototype] ?? 1.0;
}

export function ageBand(age) {
  const value = Number.isFinite(age) ? age : 30;
  return AGE_BANDS.find((band) => value <= band.max) ?? AGE_BANDS[AGE_BANDS.length - 1];
}

export function ageFactor(age) {
  return ageBand(age).factor;
}

export function bmiBand(bmi) {
  const value = Number.isFinite(bmi) ? bmi : 22;
  return BMI_BANDS.find((band) => value >= band.min && value < band.max)
    ?? BMI_BANDS.find((band) => band.key === 'normal');
}

export function bmiFactorByKey(key) {
  return BMI_BANDS.find((band) => band.key === key)?.factor ?? 1.0;
}

/** 逐小时取 uv_index 与 uv_index_clear_sky 的较大值；无效值按 0 处理。 */
export function combineHourlyUvi(hourly) {
  if (!hourly || !Array.isArray(hourly.time)) return [];
  const actual = hourly.uv_index ?? [];
  const clear = hourly.uv_index_clear_sky ?? [];
  return hourly.time.map((_, i) => {
    const a = Number.isFinite(actual[i]) ? actual[i] : 0;
    const c = Number.isFinite(clear[i]) ? clear[i] : 0;
    return Math.max(a, c);
  });
}

export function peakUvi(hourly) {
  const values = combineHourlyUvi(hourly);
  let value = 0;
  let index = -1;
  values.forEach((v, i) => {
    if (v > value) {
      value = v;
      index = i;
    }
  });
  return { value, index };
}

function hourLabel(iso, index) {
  if (typeof iso === 'string' && iso.length >= 16) return iso.slice(11, 16);
  return `${String(index).padStart(2, '0')}:00`;
}

/** 峰值前后 UV ≥ 50% 峰值且 ≥1 的连续区间。 */
export function bestWindow(hourly) {
  const values = combineHourlyUvi(hourly);
  const { value, index } = peakUvi(hourly);
  if (index < 0 || value < 1) return null;
  const threshold = Math.max(value * 0.5, 1);
  let start = index;
  let end = index;
  while (start - 1 >= 0 && values[start - 1] >= threshold) start -= 1;
  while (end + 1 < values.length && values[end + 1] >= threshold) end += 1;
  const time = hourly.time ?? [];
  return {
    start: hourLabel(time[start], start),
    end: hourLabel(time[end + 1], end + 1),
    peak: hourLabel(time[index], index),
    startIndex: start,
    endIndex: end,
    peakIndex: index,
  };
}

/**
 * 推荐时长。剂量与肥胖剂量倍数先相乘形成有效目标剂量，
 * 再按 K/UVI 换算，最后乘肤色与年龄倍数。
 */
export function recommend({ uvi, doseIu = 400, skinType = 'IV', age = 30, bmiKey = 'normal' }) {
  const k = kForUvi(uvi);
  const dose = DOSE_OPTIONS.includes(doseIu) ? doseIu : 400;
  const skin = skinFactor(skinType);
  const ageF = ageFactor(age);
  const obesity = bmiFactorByKey(bmiKey);
  const effectiveDose = dose * obesity;
  const baselineMinutes = k === null ? null : k / uvi;
  const minutes = baselineMinutes === null
    ? null
    : baselineMinutes * (effectiveDose / 400) * skin * ageF;
  return {
    uvi,
    k,
    doseIu: dose,
    effectiveDose,
    skinFactor: skin,
    ageFactor: ageF,
    obesityFactor: obesity,
    baselineMinutes,
    minutes,
    valid: minutes !== null,
    guardrail: minutes !== null && minutes > GUARDRAIL_MINUTES,
  };
}

/** 显示用：四舍五入到整数分钟，最大 999。 */
export function formatMinutes(minutes) {
  if (minutes === null || !Number.isFinite(minutes)) return '—';
  if (minutes > 999) return '>999';
  return String(Math.round(minutes));
}
