/** Open-Meteo 请求封装。无密钥、浏览器可直接跨域调用。 */

const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast';
const GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search';

export function buildGeocodeUrl(name) {
  const url = new URL(GEOCODE_URL);
  url.searchParams.set('name', String(name ?? '').trim());
  url.searchParams.set('count', '8');
  url.searchParams.set('language', 'zh');
  url.searchParams.set('countryCode', 'CN');
  url.searchParams.set('format', 'json');
  return url.toString();
}

export function buildForecastUrl(latitude, longitude) {
  const url = new URL(FORECAST_URL);
  url.searchParams.set('latitude', String(latitude));
  url.searchParams.set('longitude', String(longitude));
  url.searchParams.set(
    'hourly',
    'uv_index,uv_index_clear_sky,cloud_cover,temperature_2m,weather_code',
  );
  url.searchParams.set('daily', 'uv_index_max,sunrise,sunset');
  url.searchParams.set('timezone', 'auto');
  url.searchParams.set('forecast_days', '1');
  return url.toString();
}

async function getJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`天气服务返回 HTTP ${response.status}`);
  const data = await response.json();
  if (data && data.error) throw new Error(data.reason || '天气服务返回错误');
  return data;
}

export async function searchCity(name, signal) {
  const data = await getJson(buildGeocodeUrl(name), signal);
  return Array.isArray(data.results) ? data.results : [];
}

export async function getForecast(latitude, longitude, signal) {
  return getJson(buildForecastUrl(latitude, longitude), signal);
}
