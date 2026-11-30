import test from 'node:test';
import assert from 'node:assert/strict';
import { buildGeocodeUrl, buildForecastUrl, buildBatchForecastUrl } from '../assets/js/api.js';

test('地名搜索 URL 中文正确编码并限定中国', () => {
  const url = new URL(buildGeocodeUrl('北京'));
  assert.equal(url.origin + url.pathname, 'https://geocoding-api.open-meteo.com/v1/search');
  assert.equal(url.searchParams.get('name'), '北京');
  assert.equal(url.searchParams.get('countryCode'), 'CN');
  assert.equal(url.searchParams.get('language'), 'zh');
  assert.equal(url.searchParams.get('count'), '8');
  assert.match(url.toString(), /name=%E5%8C%97%E4%BA%AC/);
});

test('预报 URL 包含全部所需字段', () => {
  const url = new URL(buildForecastUrl(39.9075, 116.3972));
  assert.equal(url.origin + url.pathname, 'https://api.open-meteo.com/v1/forecast');
  assert.equal(url.searchParams.get('latitude'), '39.9075');
  assert.equal(url.searchParams.get('longitude'), '116.3972');
  const hourly = url.searchParams.get('hourly').split(',');
  for (const field of ['uv_index', 'uv_index_clear_sky', 'cloud_cover', 'temperature_2m', 'weather_code']) {
    assert.ok(hourly.includes(field), `缺少字段 ${field}`);
  }
  assert.equal(url.searchParams.get('timezone'), 'auto');
  assert.equal(url.searchParams.get('forecast_days'), '1');
});

test('批量预报 URL 正确的坐标序列与日字段', () => {
  const url = new URL(buildBatchForecastUrl([[39.9, 116.4], [31.2, 121.5]]));
  assert.equal(url.searchParams.get('latitude'), '39.9,31.2');
  assert.equal(url.searchParams.get('longitude'), '116.4,121.5');
  assert.equal(url.searchParams.get('daily'), 'uv_index_max,uv_index_clear_sky_max');
  assert.equal(url.searchParams.get('forecast_days'), '1');
});

test('空白地名不会抛错', () => {
  const url = new URL(buildGeocodeUrl(null));
  assert.equal(url.searchParams.get('name'), '');
});
