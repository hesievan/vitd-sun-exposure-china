/**
 * 纯计算模块：不依赖 DOM，可在浏览器中直接 import，也可在 Node 中单测。
 * 系数、阈值与文献依据见 docs/PARAMETER_PROPOSAL.md 与 docs/MODEL.md。
 *
 * 重要说明：K 与个人系数均为经验校准值，不是物理模型。
 * 低于 VITD_UVI_THRESHOLD 时皮肤无法有效合成维生素 D，此时不输出时长。
 */

/** 皮肤合成维生素 D 的 UVI 阈值。文献常见 3，此处取保守的 2.0。 */
export const VITD_UVI_THRESHOLD = 2.0;

/** 肤色时长倍数（乘在时长端）。 */
export const SKIN_FACTORS = Object.freeze({
  I: 0.7,
  II: 0.85,
  III: 1.0,
  IV: 1.0,
  V: 2.5,
  VI: 4.0,
});

/**
 * 年龄时长倍数的插值锚点（年龄, 倍数）。
 * 65+ 取 4.0 为用户指定的教科书保守上限；活体研究（Chalcraft 2020）约 2.0。
 * 以 (65, 4.0) 为平台起点做线性插值，消除分段阶跃。
 */
export const AGE_ANCHORS = Object.freeze([
  [0, 1.0],
  [50, 1.0],
  [65, 4.0],
  [Infinity, 4.0],
]);

/** 未成年人：模型未针对儿童校准。 */
export const MINOR_AGE = 18;

export const BMI_BANDS = Object.freeze([
  { key: 'under', label: '偏瘦', min: -Infinity, max: 18.5, factor: 1.0 },
  { key: 'normal', label: '正常', min: 18.5, max: 24, factor: 1.0 },
  { key: 'over', label: '超重', min: 24, max: 28, factor: 1.5 },
  { key: 'obese', label: '肥胖', min: 28, max: 30, factor: 2.0 },
  { key: 'severe', label: '重度肥胖', min: 30, max: Infinity, factor: 2.5 },
]);

export const DOSE_OPTIONS = Object.freeze([400, 600, 1000]);
export const GUARDRAIL_MINUTES = 90;

/** 模型基准暴露面积：脸 + 手背 ≈ 10%（Religi BE=0.08 / Park α=0.1）。 */
export const BASELINE_EXPOSURE_PCT = 10;

/**
 * 可勾选的暴露部位，数值为「相对基准的暴露权重」而非解剖学百分比。
 *
 * 为什么要用权重而不是 Wallace 九分法：文献校准用的是「面 + 手背」的经验值
 * 8–10%，而九分法算出的「面部 3.5% + 双手 2.5%」只有 6%。两者口径不同，
 * 直接套用会让默认状态的时长凭空变长 67%。因此以文献经验值为锚点，
 * 把默认勾选（面部 + 双手）定为 10%，其他部位按九分法比例换算。
 */
export const BODY_PARTS = Object.freeze([
  { key: 'face', label: '面部', pct: 5.8, hint: '头颈共 9%，面部约占其中 2/3' },
  { key: 'hands', label: '双手', pct: 4.2, hint: '手背 + 手掌' },
  { key: 'forearms', label: '前臂', pct: 6, hint: '双前臂，短袖露出' },
  { key: 'upperarms', label: '上臂', pct: 12, hint: '双上臂，无袖露出' },
  { key: 'calves', label: '小腿', pct: 19, hint: '双小腿，短裤或裙装' },
  { key: 'thighs', label: '大腿', pct: 24, hint: '双大腿' },
  { key: 'torso', label: '躯干', pct: 48, hint: '前后躯干，泳装水平' },
]);

/** 默认勾选：面部 + 双手，对应模型的 10% 基准。 */
export const DEFAULT_EXPOSED = Object.freeze(['face', 'hands']);

/** 由勾选部位计算暴露百分比（以文献 10% 基准为锚点，上限 100%）。 */
export function exposurePct(exposedKeys) {
  const keys = Array.isArray(exposedKeys) ? exposedKeys : DEFAULT_EXPOSED;
  const sum = BODY_PARTS
    .filter((part) => keys.includes(part.key))
    .reduce((total, part) => total + part.pct, 0);
  return Math.min(100, Math.round(sum * 10) / 10);
}

/** 暴露因子：乘在时长端。暴露越多，因子越小。无暴露时返回 null。 */
export function exposureFactor(exposedKeys) {
  const pct = exposurePct(exposedKeys);
  if (pct <= 0) return null;
  return BASELINE_EXPOSURE_PCT / pct;
}

/**
 * 个人系数总倍数超过此值时，视为超出模型实证范围。
 * 没有任何研究测量过肤色 × 年龄 × BMI 的乘积效应。
 */
export const STACKING_LIMIT = 8;

/**
 * UV→合成时长的系数 K（分钟·UVI），单位为「400 IU / III–IV 型 / 青年 / 正常体重」。
 *
 * 文献锚点 (2.5,130.5) / (4,90) / (6,72) 线性插值，区间外钳制。
 * 锚点源自原分段模型 (UVI<3→144, 3–5→90, ≥5→72) 的连续化，
 * 其中 (2.5,130.5) 是分段边界 2.5 处原分段值的中点。
 * 阈值以下由 validUV() 拦截，不做外推。
 */
export function kForUvi(uvi) {
  if (!Number.isFinite(uvi) || uvi <= 0) return null;
  if (uvi >= 6) return 72;
  if (uvi <= 2.5) return 130.5;
  if (uvi < 4) return 130.5 - (130.5 - 90) * ((uvi - 2.5) / 1.5);
  return 90 - 9 * (uvi - 4);
}

/** UV 是否足以合成维生素 D。 */
export function isAboveThreshold(uvi) {
  return Number.isFinite(uvi) && uvi >= VITD_UVI_THRESHOLD;
}

/**
 * 不确定度上界因子：真实时长落在 [minutes, minutes × factor] 内。
 * 依据原项目验证报告：K 在低 UVI 段比文献短 50–100%，高 UVI 段 <15%。
 */
export function uncertaintyFactor(uvi) {
  if (uvi < 3) return 1.8;
  if (uvi < 5) return 1.5;
  return 1.3;
}

export function skinFactor(phototype) {
  return SKIN_FACTORS[phototype] ?? 1.0;
}

/** 连续年龄倍数：50 岁前为 1.0，50–65 线性升至 4.0，65 岁及以后恒为 4.0。 */
export function ageFactor(age) {
  const value = Number.isFinite(age) ? age : 30;
  if (value <= 50) return 1.0;
  if (value >= 65) return 4.0;
  return 1.0 + 3.0 * ((value - 50) / 15);
}

export function ageBand(age) {
  const value = Number.isFinite(age) ? age : 30;
  const f = ageFactor(value);
  if (value < 50) return { key: 'u50', label: '<50 岁', factor: f };
  if (value < 65) return { key: '50_64', label: '50–64 岁', factor: f };
  if (value < 80) return { key: '65_79', label: '65–79 岁', factor: f };
  return { key: '80p', label: '≥80 岁', factor: f };
}

export function isMinor(age) {
  const value = Number.isFinite(age) ? age : 30;
  return value < MINOR_AGE;
}

export function bmiBand(bmi) {
  const value = Number.isFinite(bmi) ? bmi : 22;
  return BMI_BANDS.find((band) => value >= band.min && value < band.max)
    ?? BMI_BANDS.find((band) => band.key === 'normal');
}

export function bmiFactorByKey(key) {
  return BMI_BANDS.find((band) => band.key === key)?.factor ?? 1.0;
}

/** 逐小时只取实际预报 uv_index；晴空值仅用于展示参考，不参与任何计算。 */
export function combineHourlyUvi(hourly) {
  if (!hourly || !Array.isArray(hourly.time)) return [];
  const actual = hourly.uv_index ?? [];
  return hourly.time.map((_, i) => (Number.isFinite(actual[i]) ? actual[i] : 0));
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

/** 可合成小时的索引集合：UV ≥ 阈值。 */
export function synthesizingHours(hourly) {
  return combineHourlyUvi(hourly)
    .map((v, i) => (v >= VITD_UVI_THRESHOLD ? i : -1))
    .filter((i) => i >= 0);
}

function hourLabel(iso, index) {
  if (typeof iso === 'string' && iso.length >= 16) return iso.slice(11, 16);
  return `${String(index).padStart(2, '0')}:00`;
}

/**
 * 最佳晒太阳时段：峰值前后 UV ≥ 50% 峰值且 ≥ 阈值的连续区间。
 * 50% 为启发式阈值，非文献标准。
 */
export function bestWindow(hourly) {
  const values = combineHourlyUvi(hourly);
  const { value, index } = peakUvi(hourly);
  if (index < 0 || value < VITD_UVI_THRESHOLD) return null;
  const threshold = Math.max(value * 0.5, VITD_UVI_THRESHOLD);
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
 * 再按 K/UVI 换算，最后乘肤色、年龄与暴露因子。
 * UVI 低于阈值或无暴露时 valid=false，minutes 为 null。
 */
export function recommend({
  uvi,
  doseIu = 400,
  skinType = 'IV',
  age = 30,
  bmiKey = 'normal',
  exposed = DEFAULT_EXPOSED,
}) {
  const dose = DOSE_OPTIONS.includes(doseIu) ? doseIu : 400;
  const skin = skinFactor(skinType);
  const ageF = ageFactor(age);
  const obesity = bmiFactorByKey(bmiKey);
  const exposure = exposureFactor(exposed);
  const exposurePctValue = exposurePct(exposed);
  const effectiveDose = dose * obesity;
  const noExposure = exposure === null;
  const valid = isAboveThreshold(uvi) && !noExposure;
  const k = valid ? kForUvi(uvi) : null;
  const baselineMinutes = valid ? k / uvi : null;
  const minutes = valid
    ? baselineMinutes * (effectiveDose / 400) * skin * ageF * exposure
    : null;
  const upperMinutes = valid ? minutes * uncertaintyFactor(uvi) : null;
  const stacking = skin * ageF * obesity * (exposure ?? 1);
  return {
    uvi,
    k,
    doseIu: dose,
    effectiveDose,
    skinFactor: skin,
    ageFactor: ageF,
    obesityFactor: obesity,
    exposureFactor: exposure,
    exposurePct: exposurePctValue,
    baselineMinutes,
    minutes,
    upperMinutes,
    uncertainty: valid ? uncertaintyFactor(uvi) : null,
    valid,
    belowThreshold: !valid && Number.isFinite(uvi) && uvi > 0 && !noExposure,
    noExposure,
    guardrail: valid && minutes > GUARDRAIL_MINUTES,
    stacking,
    stackingExceeded: valid && stacking > STACKING_LIMIT,
    minor: isMinor(age),
    conservativeAge: ageFactor(age) > 1.3,
  };
}

/* ------------------------------------------------------------------ *
 * 逐小时累计剂量模型
 *
 * 为什么需要它：只用「当日 UV 峰值」算出的分钟数，含义其实是
 * 「在正午峰值那段时间需要晒多久」。用户在早晨或傍晚查询时，
 * 当前 UV 远低于峰值，直接显示该数字会系统性低估所需时间；
 * 夜间查询时甚至会给出「今天晒 12 分钟」这种不可能执行的建议。
 *
 * 数学口径（与原公式严格等价）：
 *   原式   t = K(UVI)/UVI × C
 *   定义   r(UVI) = UVI / K(UVI)   —— 每分钟合成的「400 IU 基准单位」
 *   则     C = r(UVI) × t
 *   C 为个人化目标量，r 为瞬时速率。UV 恒定时两者完全一致；
 *   UV 随时间变化时，对 r 做时间积分即可得到真实的所需时长。
 *
 * r 随 UVI 单调递增且低 UVI 段增长更慢，正好承载了
 * 「弱 UV 下 UVB 占比更低」这一物理修正（K 随 UVI 递减的含义）。
 * ------------------------------------------------------------------ */

/** 瞬时合成速率（400 IU 基准单位 / 分钟）。低于阈值时为 0。 */
export function synthesisRate(uvi) {
  if (!isAboveThreshold(uvi)) return 0;
  const k = kForUvi(uvi);
  return k ? uvi / k : 0;
}

/**
 * 个人化目标量 C（以 400 IU 基准单位计）。
 * 与 recommend() 中的系数完全一致：剂量 × BMI × 肤色 × 年龄 × 暴露。
 * 无暴露时返回 null。
 */
export function targetUnits({
  doseIu = 400,
  skinType = 'IV',
  age = 30,
  bmiKey = 'normal',
  exposed = DEFAULT_EXPOSED,
} = {}) {
  const dose = DOSE_OPTIONS.includes(doseIu) ? doseIu : 400;
  const exposure = exposureFactor(exposed);
  if (exposure === null) return null;
  return (dose * bmiFactorByKey(bmiKey)) / 400
    * skinFactor(skinType) * ageFactor(age) * exposure;
}

/**
 * 从 startIndex 小时的 startFraction 处开始累计，求达到 target 所需分钟数。
 *
 * 每小时视为该小时的平均 UVI；首小时按剩余比例计入。
 * 达到阈值以下的小时速率为 0，自动跳过（但仍消耗时间）。
 *
 * 返回：
 *   minutes    达到目标所需分钟数；今天晒不完时为 null
 *   achievable 今日剩余时间能否达成
 *   attained   今日剩余时间最多能达成的目标比例 0–1
 *   endLabel   达成时的时刻（HH:MM），未达成为 null
 *   usedMinutes 今日剩余可累计的总分钟数
 */
export function accumulateToTarget(hourly, {
  startIndex = 0,
  startFraction = 0,
  target = 1,
} = {}) {
  const values = combineHourlyUvi(hourly);
  const result = {
    minutes: null,
    achievable: false,
    attained: 0,
    endLabel: null,
    usedMinutes: 0,
  };
  if (!Number.isFinite(target) || target <= 0) {
    return { ...result, achievable: true, minutes: 0, attained: 1 };
  }
  let accumulated = 0;
  let elapsed = 0;
  for (let i = Math.max(0, startIndex); i < values.length; i += 1) {
    const fraction = i === startIndex ? Math.min(1, Math.max(0, 1 - startFraction)) : 1;
    if (fraction <= 0) continue;
    const hourMinutes = 60 * fraction;
    const gain = synthesisRate(values[i]) * hourMinutes;
    elapsed += hourMinutes;
    if (accumulated + gain >= target && gain > 0) {
      // 在该小时内按比例定位完成时刻
      const need = (target - accumulated) / synthesisRate(values[i]);
      const usedBefore = elapsed - hourMinutes;
      result.minutes = usedBefore + need;
      result.achievable = true;
      result.attained = 1;
      // 结束时刻 = 当前时刻（含小时内已过去的部分）+ 所需分钟数
      const endTotal = startIndex * 60 + startFraction * 60 + usedBefore + need;
      const endHour = Math.min(23, Math.floor(endTotal / 60));
      const endMin = Math.min(59, Math.round(endTotal % 60));
      result.endLabel = `${String(endHour).padStart(2, '0')}:${String(endMin).padStart(2, '0')}`;
      result.usedMinutes = elapsed;
      return result;
    }
    accumulated += gain;
  }
  result.attained = Math.min(1, accumulated / target);
  result.usedMinutes = elapsed;
  return result;
}

/* ------------------------------------------------------------------ *
 * 晒伤（红斑）风险估算
 *
 * 依据：1 UVI = 25 mW/m² 红斑加权辐照度，1 SED = 100 J/m²，
 * 故 UVI 持续 1 小时的剂量 = 0.025 × 3600 / 100 = 0.9 SED。
 * MED（最小红斑剂量）按 Fitzpatrick 分型取常用下限附近的保守值。
 * 这是「首次可见红斑」的参考量，未计入晒黑适应、海拔与反射增益。
 * ------------------------------------------------------------------ */

export const MED_SED = Object.freeze({
  I: 2.5,
  II: 3.0,
  III: 4.0,
  IV: 5.0,
  V: 6.5,
  VI: 10.0,
});

const SED_PER_UVI_HOUR = 0.9;

/** 该肤质在给定 UVI 下出现红斑的参考分钟数；UVI≤0 时返回 null。 */
export function sunburnMinutes(uvi, phototype = 'IV') {
  if (!Number.isFinite(uvi) || uvi <= 0) return null;
  const med = MED_SED[phototype] ?? MED_SED.IV;
  return (med / (uvi * SED_PER_UVI_HOUR)) * 60;
}

/** 显示用：四舍五入到整数分钟，超过 max 显示「>max」。 */
export function formatMinutes(minutes, max = 999) {
  if (minutes === null || !Number.isFinite(minutes)) return '—';
  if (minutes > max) return `>${max}`;
  return String(Math.round(minutes));
}
