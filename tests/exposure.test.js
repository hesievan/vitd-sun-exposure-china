import test from 'node:test';
import assert from 'node:assert/strict';
import {
  recommend,
  targetUnits,
  synthesisRate,
  accumulateToTarget,
  sunburnMinutes,
  kForUvi,
  VITD_UVI_THRESHOLD,
} from '../assets/js/model.js';

const BASE = {
  doseIu: 400, skinType: 'IV', age: 30, bmiKey: 'normal', exposed: ['face', 'hands'],
};

function flatHourly(uvi) {
  return {
    time: Array.from({ length: 24 }, (_, i) => `2026-12-06T${String(i).padStart(2, '0')}:00`),
    uv_index: Array(24).fill(uvi),
  };
}

const DAY_CURVE = [0, 0, 0, 0, 0, 0, 0.5, 1.5, 3, 4.5, 5.5, 6, 6, 5.5, 4.5, 3, 1.5, 0.5, 0, 0, 0, 0, 0, 0];
const dayHourly = {
  time: DAY_CURVE.map((_, i) => `2026-12-06T${String(i).padStart(2, '0')}:00`),
  uv_index: DAY_CURVE,
};

test('合成速率：阈值以下为 0，且随 UVI 单调递增', () => {
  assert.equal(synthesisRate(0), 0);
  assert.equal(synthesisRate(1.9), 0);
  assert.equal(synthesisRate(VITD_UVI_THRESHOLD), VITD_UVI_THRESHOLD / kForUvi(VITD_UVI_THRESHOLD));
  let prev = 0;
  for (const uvi of [2, 2.5, 3, 4, 5, 6, 8, 11]) {
    const rate = synthesisRate(uvi);
    assert.ok(rate > prev, `UVI ${uvi} 的速率应大于前一档`);
    prev = rate;
  }
});

test('目标单位与 recommend 的系数口径一致', () => {
  for (const uvi of [2.5, 4, 6, 8]) {
    for (const opts of [
      BASE,
      { ...BASE, doseIu: 1000 },
      { ...BASE, skinType: 'VI', age: 70, bmiKey: 'obese' },
      { ...BASE, exposed: ['face', 'hands', 'forearms'] },
    ]) {
      const result = recommend({ uvi, ...opts });
      const target = targetUnits(opts);
      // t = C / r  ⇒  C = t × r
      assert.ok(Math.abs(result.minutes * synthesisRate(uvi) - target) < 1e-9);
    }
  }
});

test('目标单位为 null 当且仅当无任何暴露部位', () => {
  assert.equal(targetUnits({ ...BASE, exposed: [] }), null);
  assert.ok(targetUnits(BASE) > 0);
});

test('UV 恒定时，累计法与原公式完全等价', () => {
  for (const uvi of [2.5, 3, 4, 5, 6, 8, 11]) {
    const expected = recommend({ uvi, ...BASE }).minutes;
    const actual = accumulateToTarget(flatHourly(uvi), {
      startIndex: 0, startFraction: 0, target: targetUnits(BASE),
    });
    assert.ok(actual.achievable);
    assert.ok(Math.abs(actual.minutes - expected) < 1e-9, `UVI ${uvi} 下应一致`);
    assert.equal(actual.attained, 1);
  }
});

test('同一日内不同时刻出发，所需时长不同', () => {
  const target = targetUnits(BASE);
  const morning = accumulateToTarget(dayHourly, { startIndex: 7, target });
  const noon = accumulateToTarget(dayHourly, { startIndex: 11, target });
  assert.ok(morning.achievable && noon.achievable);
  assert.ok(morning.minutes > noon.minutes * 3, '清晨低 UV 出发应显著更久');
  assert.equal(noon.minutes, recommend({ uvi: 6, ...BASE }).minutes);
});

test('傍晚以后 UV 低于阈值，判定为今日无法完成', () => {
  const target = targetUnits(BASE);
  const evening = accumulateToTarget(dayHourly, { startIndex: 18, target });
  assert.equal(evening.achievable, false);
  assert.equal(evening.attained, 0);
  assert.equal(evening.minutes, null);
});

test('剩余日照只能完成部分目标时返回达成比例', () => {
  const target = targetUnits(BASE) * 100; // 极大目标
  const result = accumulateToTarget(dayHourly, { startIndex: 11, target });
  assert.equal(result.achievable, false);
  assert.ok(result.attained > 0 && result.attained < 1);
  assert.ok(result.usedMinutes > 0);
});

test('首小时按剩余比例计入，不会重复累计整小时', () => {
  const target = targetUnits(BASE);
  const whole = accumulateToTarget(flatHourly(6), { startIndex: 10, startFraction: 0, target });
  const half = accumulateToTarget(flatHourly(6), { startIndex: 10, startFraction: 0.5, target });
  assert.ok(Math.abs(whole.minutes - half.minutes) < 1e-9, '恒定 UV 下起点不影响所需时长');
  // 起点晚 30 分钟，结束时刻也相应晚 30 分钟
  const toMin = (label) => { const [h, m] = label.split(':').map(Number); return h * 60 + m; };
  assert.ok(Math.abs(toMin(half.endLabel) - toMin(whole.endLabel) - 30) <= 1);
});

test('完成时刻标签与所需分钟数一致', () => {
  const target = targetUnits(BASE);
  const result = accumulateToTarget(dayHourly, { startIndex: 11, target });
  assert.match(result.endLabel, /^\d{2}:\d{2}$/);
  const [h, m] = result.endLabel.split(':').map(Number);
  assert.ok(Math.abs(h * 60 + m - (11 * 60 + result.minutes)) <= 1);
});

test('非整点出发时，完成时刻包含当前小时内已过去的时间', () => {
  const target = targetUnits(BASE);
  const result = accumulateToTarget(flatHourly(6), {
    startIndex: 14, startFraction: 35 / 60, target,
  });
  assert.equal(Math.round(result.minutes), 12); // UVI 恒为 6 → 12 分钟
  assert.equal(result.endLabel, '14:47'); // 14:35 + 12 分钟，而非 14:12
});

test('目标为 0 或负值时立即完成', () => {
  const result = accumulateToTarget(dayHourly, { startIndex: 11, target: 0 });
  assert.equal(result.minutes, 0);
  assert.equal(result.achievable, true);
});

test('空数据不抛异常，返回无法完成', () => {
  const result = accumulateToTarget({}, { startIndex: 0, target: 1 });
  assert.equal(result.achievable, false);
  assert.equal(result.minutes, null);
});

test('晒伤时间随 UVI 增加而缩短，浅肤色更短', () => {
  assert.equal(sunburnMinutes(0), null);
  assert.equal(sunburnMinutes(-1), null);
  assert.ok(sunburnMinutes(8, 'I') < sunburnMinutes(8, 'VI'));
  assert.ok(sunburnMinutes(10, 'IV') < sunburnMinutes(4, 'IV'));
  // UVI=8、I 型约 21 分钟，符合「夏日正午十余分钟即晒伤」的常识量级
  assert.ok(sunburnMinutes(8, 'I') > 15 && sunburnMinutes(8, 'I') < 30);
  // 1 UVI 持续 1 小时 = 0.9 SED ⇒ IV 型 5 SED 在 UVI=5 时约 67 分钟
  assert.ok(Math.abs(sunburnMinutes(5, 'IV') - (5 / (5 * 0.9)) * 60) < 1e-9);
});
