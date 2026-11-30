/** Open-Meteo 请求封装。无密钥、浏览器可直接跨域调用。 */

const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast';
const GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search';
const BATCH_SIZE = 320;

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

/** 批量日 UV 请求 URL：points 为 [lat, lon] 数组。 */
export function buildBatchForecastUrl(points) {
  const url = new URL(FORECAST_URL);
  url.searchParams.set('latitude', points.map((p) => p[0]).join(','));
  url.searchParams.set('longitude', points.map((p) => p[1]).join(','));
  url.searchParams.set('daily', 'uv_index_max,uv_index_clear_sky_max');
  url.searchParams.set('timezone', 'auto');
  url.searchParams.set('forecast_days', '1');
  return url.toString();
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchBatch(points, signal) {
  let lastError;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const response = await fetch(buildBatchForecastUrl(points), { signal });
      if (response.status === 429 || response.status >= 500) {
        const retryAfter = Number(response.headers.get('retry-after'));
        const wait = Number.isFinite(retryAfter) && retryAfter > 0
          ? retryAfter * 1000
          : 3000 * (attempt + 1);
        throw new Error(`retryable:${response.status}:${wait}`);
      }
      if (!response.ok) throw new Error(`天气服务返回 HTTP ${response.status}`);
      const data = await response.json();
      if (data && data.error) throw new Error(data.reason || '天气服务返回错误');
      if (!Array.isArray(data)) throw new Error('批量预报返回格式异常');
      return data;
    } catch (error) {
      if (signal?.aborted) throw error;
      lastError = error;
      const parts = String(error.message).split(':');
      if (parts[0] !== 'retryable') throw error;
      await sleep(Number(parts[2]) || 3000 * (attempt + 1));
    }
  }
  if (String(lastError?.message).startsWith('retryable:')) {
    const status = lastError.message.split(':')[1];
    throw new Error(`天气服务暂时限流（HTTP ${status}），请稍后重试`);
  }
  throw lastError;
}

/**
 * 分批获取全国网格的当日 UV 峰值。
 * 逐批串行并在批间等待，避免触发 Open-Meteo 的 429 限速。
 */
export async function getBatchForecast(points, { onProgress, signal } = {}) {
  const values = new Array(points.length).fill(null);
  let date = '';
  for (let start = 0; start < points.length; start += BATCH_SIZE) {
    if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
    const chunk = points.slice(start, start + BATCH_SIZE);
    const data = await fetchBatch(chunk, signal);
    data.forEach((item, i) => {
      const actual = item.daily?.uv_index_max?.[0];
      const clear = item.daily?.uv_index_clear_sky_max?.[0];
      const a = Number.isFinite(actual) ? actual : 0;
      const c = Number.isFinite(clear) ? clear : 0;
      values[start + i] = Math.max(a, c);
    });
    if (!date && data[0]?.daily?.time?.[0]) date = data[0].daily.time[0];
    onProgress?.(Math.min(start + chunk.length, points.length), points.length);
    if (start + BATCH_SIZE < points.length) await sleep(1500);
  }
  return { values, date };
}

export async function getForecast(latitude, longitude, signal) {
  return getJson(buildForecastUrl(latitude, longitude), signal);
}
