import test from 'node:test';
import assert from 'node:assert/strict';
import {
  kForUvi,
  skinFactor,
  ageFactor,
  bmiBand,
  bmiFactorByKey,
  combineHourlyUvi,
  peakUvi,
  bestWindow,
  recommend,
  formatMinutes,
  GUARDRAIL_MINUTES,
} from '../assets/js/model.js';

test('K 系数按文献锚点连续插值，无断崖', () => {
  assert.equal(kForUvi(0), null);
  assert.equal(kForUvi(-1), null);
  assert.equal(kForUvi(Number.NaN), null);
  assert.equal(kForUvi(1.5), 144);
  assert.equal(kForUvi(2), 144);
  assert.equal(kForUvi(3), 117);
  assert.equal(kForUvi(4), 90);
  assert.equal(kForUvi(5), 81);
  assert.equal(kForUvi(6), 72);
  assert.equal(kForUvi(100), 72);

  // UVI=3 与 5 附近不再有几十分钟的跳变
  assert.ok(Math.abs(kForUvi(3.01) - kForUvi(2.99)) < 1);
  assert.ok(Math.abs(kForUvi(5.01) - kForUvi(4.99)) < 1);
});

test('肤色与年龄倍数', () => {
  assert.equal(skinFactor('I'), 0.7);
  assert.equal(skinFactor('II'), 0.85);
  assert.equal(skinFactor('III'), 1.0);
  assert.equal(skinFactor('IV'), 1.0);
  assert.equal(skinFactor('V'), 2.5);
  assert.equal(skinFactor('VI'), 4.0);
  assert.equal(skinFactor('未知'), 1.0);

  assert.equal(ageFactor(30), 1.0);
  assert.equal(ageFactor(55), 1.3);
  assert.equal(ageFactor(70), 4.0);
  assert.equal(ageFactor(85), 4.0);
  assert.equal(ageFactor(Number.NaN), 1.0);
});

test('BMI 分类与剂量倍数', () => {
  assert.equal(bmiBand(17).key, 'under');
  assert.equal(bmiBand(22).key, 'normal');
  assert.equal(bmiBand(26).key, 'over');
  assert.equal(bmiBand(29).key, 'obese');
  assert.equal(bmiBand(32).key, 'severe');
  assert.equal(bmiFactorByKey('over'), 1.5);
  assert.equal(bmiFactorByKey('obese'), 2.0);
  assert.equal(bmiFactorByKey('severe'), 2.5);
  assert.equal(bmiFactorByKey('不存在'), 1.0);
});

test('逐小时 UV 只取实际值，晴空值不参与计算', () => {
  const hourly = {
    time: ['2026-11-30T12:00', '2026-11-30T13:00', '2026-11-30T14:00'],
    uv_index: [1.2, 2.5, null],
    uv_index_clear_sky: [1.8, 2.0, 3.1],
  };
  assert.deepEqual(combineHourlyUvi(hourly), [1.2, 2.5, 0]);
  assert.deepEqual(peakUvi(hourly), { value: 2.5, index: 1 });
  assert.deepEqual(combineHourlyUvi(null), []);
});

test('最佳时段返回峰值前后连续区间', () => {
  const time = Array.from(
    { length: 24 },
    (_, i) => `2026-11-30T${String(i).padStart(2, '0')}:00`,
  );
  const uv_index = Array(24).fill(0);
  uv_index[11] = 1.2;
  uv_index[12] = 2.0;
  uv_index[13] = 2.5;
  uv_index[14] = 1.8;
  uv_index[15] = 0.8;
  const window = bestWindow({ time, uv_index, uv_index_clear_sky: Array(24).fill(0) });
  assert.equal(window.start, '12:00');
  assert.equal(window.end, '15:00');
  assert.equal(window.peak, '13:00');
  assert.equal(bestWindow({ time, uv_index: Array(24).fill(0) }), null);
});

test('推荐时长按剂量、肤色、年龄、体型正确缩放', () => {
  const base = recommend({ uvi: 2.55, doseIu: 400, skinType: 'IV', age: 30, bmiKey: 'normal' });
  assert.ok(Math.abs(base.minutes - kForUvi(2.55) / 2.55) < 1e-9);
  assert.equal(base.baselineMinutes, base.minutes);
  assert.equal(base.guardrail, false);

  const dose600 = recommend({ uvi: 2.55, doseIu: 600 });
  assert.ok(Math.abs(dose600.minutes - base.minutes * 1.5) < 1e-9);

  const dark = recommend({ uvi: 2.55, skinType: 'VI' });
  assert.ok(Math.abs(dark.minutes - base.minutes * 4) < 1e-9);

  const old = recommend({ uvi: 2.55, age: 70 });
  assert.ok(Math.abs(old.minutes - base.minutes * 4) < 1e-9);

  const obese = recommend({ uvi: 2.55, doseIu: 400, bmiKey: 'severe' });
  assert.equal(obese.effectiveDose, 1000);
  assert.ok(Math.abs(obese.minutes - base.minutes * 2.5) < 1e-9);
});

test('极端组合触发 90 分钟护栏但仍保留数值', () => {
  const result = recommend({
    uvi: 2.55,
    doseIu: 1000,
    skinType: 'VI',
    age: 85,
    bmiKey: 'severe',
  });
  assert.equal(result.guardrail, true);
  assert.ok(result.minutes > GUARDRAIL_MINUTES);
  assert.ok(Number.isFinite(result.minutes));
});

test('夜间无 UV 时不产生 NaN 或 Infinity', () => {
  const result = recommend({ uvi: 0, doseIu: 400 });
  assert.equal(result.valid, false);
  assert.equal(result.minutes, null);
  assert.equal(result.guardrail, false);
});

test('分钟格式化', () => {
  assert.equal(formatMinutes(56.47), '56');
  assert.equal(formatMinutes(null), '—');
  assert.equal(formatMinutes(1500), '>999');
});
