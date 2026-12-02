import test from 'node:test';
import assert from 'node:assert/strict';
import { project, colorForUvi, LEGEND } from '../assets/js/map.js';
import { MAP_GRID } from '../assets/js/map-grid.js';
import { MAP_BOUNDARY, MAP_PROVINCES } from '../assets/js/map-boundary.js';

test('Albers 投影输出有限值且中心点方向合理', () => {
  const [x, y] = project(105, 35);
  assert.ok(Number.isFinite(x) && Number.isFinite(y));
  assert.ok(Math.abs(x) < 1);
  const [eastX] = project(120, 35);
  const [, northY] = project(105, 50);
  assert.ok(eastX > x, '东经更大应投影到更右');
  assert.ok(Number.isFinite(northY));
});

test('UV 分级配色覆盖所有阈值', () => {
  assert.deepEqual(colorForUvi(8), [192, 57, 43]);
  assert.deepEqual(colorForUvi(5.5), [230, 118, 42]);
  assert.deepEqual(colorForUvi(4.5), [242, 176, 61]);
  assert.deepEqual(colorForUvi(3.5), [121, 169, 139]);
  assert.deepEqual(colorForUvi(2.6), [143, 184, 212]);
  assert.deepEqual(colorForUvi(2.0), [91, 131, 179]);
  assert.deepEqual(colorForUvi(1.99), [150, 150, 150]);
  assert.deepEqual(colorForUvi(0), [150, 150, 150]);
  assert.equal(LEGEND.length, 7);
  const last = LEGEND[LEGEND.length - 1];
  assert.equal(last.label, '无法合成');
  assert.equal(last.hatched, true);
});

test('网格与边界数据规模合理', () => {
  assert.ok(MAP_GRID.length > 800 && MAP_GRID.length < 1200);
  assert.ok(MAP_GRID.every(([lat, lon]) => lat >= 18 && lat <= 55 && lon >= 73 && lon <= 135));
  assert.ok(MAP_BOUNDARY.length > 0);
  assert.ok(MAP_PROVINCES.length >= 30);
});
