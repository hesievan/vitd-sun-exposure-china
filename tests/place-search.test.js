import test from 'node:test';
import assert from 'node:assert/strict';
import { searchPlaces, normalizePlaceName } from '../assets/js/place-search.js';
import { ADMIN_PLACES } from '../assets/js/admin-places.js';

test('行政后缀归一化让县名可匹配', () => {
  assert.equal(normalizePlaceName('墨脱县'), '墨脱');
  assert.equal(normalizePlaceName('延吉市'), '延吉');
  assert.equal(normalizePlaceName('昆明市'), '昆明');
  assert.equal(normalizePlaceName('北京'), '北京');
});

test('Open-Meteo 查不到的县级地名可本地命中', () => {
  for (const name of ['墨脱', '延吉', '稻城', '平遥']) {
    const hits = searchPlaces(name, 3);
    assert.ok(hits.length > 0, `${name} 应有结果`);
    assert.ok(hits[0].name.includes(name), `${name} 首条应匹配，实际 ${hits[0].name}`);
    assert.ok(Number.isFinite(hits[0].lat) && Number.isFinite(hits[0].lon));
  }
});

test('搜索结果带省市上下文且限制数量', () => {
  const hits = searchPlaces('墨脱', 5);
  assert.equal(hits.length, 1);
  assert.equal(hits[0].province, '西藏自治区');
  assert.equal(hits[0].city, '林芝市');
  assert.ok(hits[0].lat > 25 && hits[0].lat < 35);
  assert.ok(hits[0].lon > 80 && hits[0].lon < 105);
});

test('空查询与过短查询不返回结果', () => {
  assert.deepEqual(searchPlaces(''), []);
  assert.deepEqual(searchPlaces('北'), []);
});

test('行政区划索引覆盖省、市、县三级', () => {
  assert.ok(ADMIN_PLACES.length > 3000);
  const levels = new Set(ADMIN_PLACES.map((row) => row[5]));
  assert.ok(levels.has(0) && levels.has(1) && levels.has(2));
});
