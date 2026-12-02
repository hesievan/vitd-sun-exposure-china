import test from 'node:test';
import assert from 'node:assert/strict';
import {
  VITD_UVI_THRESHOLD,
  MINOR_AGE,
  STACKING_LIMIT,
  kForUvi,
  exposurePct,
  exposureFactor,
  isAboveThreshold,
  uncertaintyFactor,
  skinFactor,
  ageFactor,
  ageBand,
  isMinor,
  bmiBand,
  bmiFactorByKey,
  combineHourlyUvi,
  peakUvi,
  bestWindow,
  synthesizingHours,
  recommend,
  formatMinutes,
  GUARDRAIL_MINUTES,
} from '../assets/js/model.js';

test('UVI 低于 2.0 时判定为无法合成', () => {
  assert.equal(VITD_UVI_THRESHOLD, 2.0);
  assert.equal(isAboveThreshold(0), false);
  assert.equal(isAboveThreshold(0.5), false);
  assert.equal(isAboveThreshold(1.99), false);
  assert.equal(isAboveThreshold(2.0), true);
  assert.equal(isAboveThreshold(10), true);
  assert.equal(isAboveThreshold(Number.NaN), false);
});

test('K 系数有界、连续，低段不再外推到无穷', () => {
  assert.equal(kForUvi(0), null);
  assert.equal(kForUvi(-1), null);
  assert.equal(kForUvi(Number.NaN), null);
  assert.equal(kForUvi(0.5), 130.5);
  assert.equal(kForUvi(2.0), 130.5);
  assert.equal(kForUvi(2.5), 130.5);
  assert.equal(kForUvi(3), 117);
  assert.equal(kForUvi(4), 90);
  assert.equal(kForUvi(5), 81);
  assert.equal(kForUvi(6), 72);
  assert.equal(kForUvi(100), 72);
  // 分段点处连续
  assert.ok(Math.abs(kForUvi(2.49) - kForUvi(2.51)) < 3);
  assert.ok(Math.abs(kForUvi(3.99) - kForUvi(4.01)) < 1);
  assert.ok(Math.abs(kForUvi(5.99) - kForUvi(6.01)) < 1);
});

test('不确定度上界随 UV 段递减', () => {
  assert.equal(uncertaintyFactor(2.0), 1.8);
  assert.equal(uncertaintyFactor(2.99), 1.8);
  assert.equal(uncertaintyFactor(3), 1.5);
  assert.equal(uncertaintyFactor(4.99), 1.5);
  assert.equal(uncertaintyFactor(5), 1.3);
  assert.equal(uncertaintyFactor(10), 1.3);
});

test('肤色倍数', () => {
  assert.equal(skinFactor('I'), 0.7);
  assert.equal(skinFactor('II'), 0.85);
  assert.equal(skinFactor('III'), 1.0);
  assert.equal(skinFactor('IV'), 1.0);
  assert.equal(skinFactor('V'), 2.5);
  assert.equal(skinFactor('VI'), 4.0);
  assert.equal(skinFactor('未知'), 1.0);
});

test('年龄倍数连续插值，无生日阶跃，65+ 为 4.0', () => {
  assert.equal(ageFactor(1), 1.0);
  assert.equal(ageFactor(30), 1.0);
  assert.equal(ageFactor(50), 1.0);
  assert.equal(ageFactor(55), 2.0);
  assert.equal(ageFactor(57.5), 2.5);
  assert.equal(ageFactor(60), 3.0);
  assert.equal(ageFactor(64), 3.8);
  assert.equal(ageFactor(65), 4.0);
  assert.equal(ageFactor(80), 4.0);
  assert.equal(ageFactor(120), 4.0);
  assert.equal(ageFactor(Number.NaN), 1.0);
  // 关键：生日不再阶跃
  assert.ok(Math.abs(ageFactor(64.99) - ageFactor(65.01)) < 0.01);
  assert.ok(Math.abs(ageFactor(49.99) - ageFactor(50.01)) < 0.01);
});

test('年龄分段标签与未成年人判定', () => {
  assert.equal(ageBand(30).label, '<50 岁');
  assert.equal(ageBand(55).label, '50–64 岁');
  assert.equal(ageBand(70).label, '65–79 岁');
  assert.equal(ageBand(85).label, '≥80 岁');
  assert.equal(MINOR_AGE, 18);
  assert.equal(isMinor(1), true);
  assert.equal(isMinor(17), true);
  assert.equal(isMinor(18), false);
  assert.equal(isMinor(30), false);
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
    time: ['2026-12-02T12:00', '2026-12-02T13:00', '2026-12-02T14:00'],
    uv_index: [1.2, 2.5, null],
    uv_index_clear_sky: [1.8, 2.0, 3.1],
  };
  assert.deepEqual(combineHourlyUvi(hourly), [1.2, 2.5, 0]);
  assert.deepEqual(peakUvi(hourly), { value: 2.5, index: 1 });
  assert.deepEqual(combineHourlyUvi(null), []);
});

test('可合成小时：只包含达到阈值的小时', () => {
  const time = Array.from({ length: 24 }, (_, i) => `2026-12-02T${String(i).padStart(2, '0')}:00`);
  const uv = Array(24).fill(0);
  uv[10] = 1.5; uv[11] = 2.1; uv[12] = 3.0; uv[13] = 2.5; uv[14] = 1.0;
  assert.deepEqual(synthesizingHours({ time, uv_index: uv }), [11, 12, 13]);
});

test('最佳时段：峰值低于阈值时返回 null，否则用 50% 且不低于阈值', () => {
  const time = Array.from({ length: 24 }, (_, i) => `2026-12-02T${String(i).padStart(2, '0')}:00`);
  const zero = Array(24).fill(0);
  const low = [...zero]; low[12] = 1.8;
  assert.equal(bestWindow({ time, uv_index: low }), null, '峰值 1.8 低于阈值 2.0 应无时段');

  // 14:00 的 1.8 虽 ≥ 峰值 50%(1.25)，但低于阈值 2.0，故区间在 14:00 结束
  const uv = [...zero]; uv[11] = 1.2; uv[12] = 2.0; uv[13] = 2.5; uv[14] = 1.8; uv[15] = 0.8;
  const w = bestWindow({ time, uv_index: uv });
  assert.equal(w.start, '12:00');
  assert.equal(w.end, '14:00');
  assert.equal(w.peak, '13:00');
  assert.equal(bestWindow({ time, uv_index: zero }), null);
});

test('推荐区间按剂量、肤色、年龄、体型正确缩放', () => {
  const base = recommend({ uvi: 3, doseIu: 400, skinType: 'IV', age: 30, bmiKey: 'normal' });
  assert.ok(Math.abs(base.minutes - kForUvi(3) / 3) < 1e-9);
  assert.equal(base.baselineMinutes, base.minutes);
  assert.ok(Math.abs(base.upperMinutes - base.minutes * 1.5) < 1e-9);
  assert.equal(base.uncertainty, 1.5);
  assert.equal(base.guardrail, false);
  assert.equal(base.valid, true);
  assert.equal(base.belowThreshold, false);

  const dose600 = recommend({ uvi: 3, doseIu: 600 });
  assert.ok(Math.abs(dose600.minutes - base.minutes * 1.5) < 1e-9);

  const dark = recommend({ uvi: 3, skinType: 'VI' });
  assert.ok(Math.abs(dark.minutes - base.minutes * 4) < 1e-9);

  const old = recommend({ uvi: 3, age: 70 });
  assert.ok(Math.abs(old.minutes - base.minutes * 4) < 1e-9);

  const obese = recommend({ uvi: 3, doseIu: 400, bmiKey: 'severe' });
  assert.equal(obese.effectiveDose, 1000);
  assert.ok(Math.abs(obese.minutes - base.minutes * 2.5) < 1e-9);
});

test('低于阈值时 valid=false 且 minutes 为 null，不产生数字', () => {
  for (const uvi of [0, 0.3, 0.8, 1.5, 1.99]) {
    const r = recommend({ uvi, doseIu: 400 });
    assert.equal(r.valid, false, `UVI ${uvi} 应无效`);
    assert.equal(r.minutes, null);
    assert.equal(r.upperMinutes, null);
    assert.equal(r.guardrail, false);
  }
  const zero = recommend({ uvi: 0 });
  assert.equal(zero.belowThreshold, false, 'UVI=0 不算「低于阈值」，而是无 UV');
  const low = recommend({ uvi: 1.5 });
  assert.equal(low.belowThreshold, true);
});

test('极端组合触发 90 分钟护栏与叠加超界，但保留区间数值', () => {
  const r = recommend({ uvi: 2.5, doseIu: 1000, skinType: 'VI', age: 85, bmiKey: 'severe' });
  assert.equal(r.guardrail, true);
  assert.ok(r.minutes > GUARDRAIL_MINUTES);
  assert.ok(r.stacking > STACKING_LIMIT);
  assert.equal(r.stackingExceeded, true);
  assert.ok(Number.isFinite(r.minutes));
  assert.ok(r.upperMinutes > r.minutes);
});

test('叠加倍数正常范围不触发超界', () => {
  assert.equal(recommend({ uvi: 5 }).stackingExceeded, false);
  assert.equal(recommend({ uvi: 5, skinType: 'VI' }).stackingExceeded, false); // 4.0
  assert.equal(recommend({ uvi: 5, age: 70 }).stackingExceeded, false); // 4.0
  assert.equal(recommend({ uvi: 5, skinType: 'VI', age: 70 }).stackingExceeded, true); // 16
});

test('未成年与保守年龄标记', () => {
  assert.equal(recommend({ uvi: 5, age: 10 }).minor, true);
  assert.equal(recommend({ uvi: 5, age: 30 }).minor, false);
  assert.equal(recommend({ uvi: 5, age: 30 }).conservativeAge, false);
  assert.equal(recommend({ uvi: 5, age: 55 }).conservativeAge, true);
});

test('分钟格式化', () => {
  assert.equal(formatMinutes(56.47), '56');
  assert.equal(formatMinutes(null), '—');
  assert.equal(formatMinutes(1500), '>999');
  assert.equal(formatMinutes(1500, 9999), '1500');
  assert.equal(formatMinutes(20000, 9999), '>9999');
});

// ---- 暴露面积 ----
import {
  BASELINE_EXPOSURE_PCT,
  BODY_PARTS,
  DEFAULT_EXPOSED,
} from '../assets/js/model.js';

test('默认暴露（面部 + 双手）精确等于模型基准 10%', () => {
  assert.equal(BASELINE_EXPOSURE_PCT, 10);
  assert.equal(exposurePct(DEFAULT_EXPOSED), 10);
  assert.equal(exposureFactor(DEFAULT_EXPOSED), 1);
  // 不传 exposed 时也用默认，与旧行为一致
  const r = recommend({ uvi: 3 });
  assert.equal(r.exposureFactor, 1);
  assert.ok(Math.abs(r.minutes - kForUvi(3) / 3) < 1e-9);
});

test('暴露面积与时长严格成反比', () => {
  const base = recommend({ uvi: 3, exposed: DEFAULT_EXPOSED }); // 10%
  // 任取一组更少的暴露：时长应按 10/pct 放大
  const less = recommend({ uvi: 3, exposed: ['face'] });
  assert.ok(Math.abs(less.exposureFactor - 10 / less.exposurePct) < 1e-9);
  assert.ok(Math.abs(less.minutes / base.minutes - base.exposurePct / less.exposurePct) < 1e-9);
  assert.ok(less.minutes > base.minutes);

  // 反向：暴露更多 → 时长更短，且比值等于面积反比
  const more = recommend({ uvi: 3, exposed: ['face', 'hands', 'forearms', 'upperarms', 'calves'] });
  assert.ok(more.exposurePct > base.exposurePct);
  assert.ok(more.minutes < base.minutes);
  assert.ok(Math.abs(more.minutes / base.minutes - base.exposurePct / more.exposurePct) < 1e-9);
});

test('全遮蔽时无法合成，不产生数字', () => {
  const r = recommend({ uvi: 5, exposed: [] });
  assert.equal(r.exposurePct, 0);
  assert.equal(r.exposureFactor, null);
  assert.equal(r.noExposure, true);
  assert.equal(r.valid, false);
  assert.equal(r.minutes, null);
  assert.equal(r.belowThreshold, false, '无暴露不算「低于阈值」');
});

test('暴露百分比上限 100%', () => {
  const all = BODY_PARTS.map((p) => p.key);
  assert.equal(exposurePct(all), 100);
  assert.ok(exposureFactor(all) > 0);
});

test('部位表键唯一且均为正值', () => {
  const keys = BODY_PARTS.map((p) => p.key);
  assert.equal(new Set(keys).size, keys.length);
  BODY_PARTS.forEach((p) => assert.ok(p.pct > 0));
});
