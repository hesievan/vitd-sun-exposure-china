/** Open-Meteo 请求封装。无密钥、浏览器可直接跨域调用。 */

const FORECAST_URL = 'https://api.open-meteo.com/v1/forecast';
const GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search';
const BATCH_SIZE = 480;
const MAX_RETRY_WAIT_MS = 10000;
const REQUEST_TIMEOUT_MS = 20000;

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

/**
 * 合并外部取消信号与超时信号。
 * AbortSignal.any 需要 Chrome 116+ / Firefox 124+ / Safari 17.4+，
 * 旧浏览器上必须降级，否则整个请求层会直接抛 TypeError。
 */
function mergeSignals(external, timeout) {
  if (!external) return timeout;
  if (typeof AbortSignal.any === 'function') return AbortSignal.any([external, timeout]);
  const controller = new AbortController();
  const forward = (sig) => {
    if (sig.aborted) controller.abort();
    else sig.addEventListener('abort', () => controller.abort(), { once: true });
  };
  forward(external);
  forward(timeout);
  return controller.signal;
}

function quotaError() {
  return new Error('天气服务请求过于频繁：免费额度已用尽，请约一小时后重试');
}

async function getJson(url, signal) {
  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), REQUEST_TIMEOUT_MS);
  let response;
  try {
    response = await fetch(url, { signal: mergeSignals(signal, timeout.signal) });
  } catch (error) {
    if (error.name === 'AbortError' && !signal?.aborted) {
      throw new Error('请求超时，请检查网络后重试');
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
  if (response.status === 429) throw quotaError();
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
  url.searchParams.set('daily', 'uv_index_max');
  url.searchParams.set('timezone', 'auto');
  url.searchParams.set('forecast_days', '1');
  return url.toString();
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchBatch(points, signal) {
  let lastError;
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      // 单次请求超时，避免连接挂死
      const timeout = new AbortController();
      const timer = setTimeout(() => timeout.abort(), REQUEST_TIMEOUT_MS);
      const merged = mergeSignals(signal, timeout.signal);
      let response;
      try {
        response = await fetch(buildBatchForecastUrl(points), {
          signal: mergeSignals(signal, timeout.signal),
        });
      } finally {
        clearTimeout(timer);
      }
      if (response.status === 429) {
        // 同一小时内重试没有意义，直接快速失败，避免让用户干等
        throw quotaError();
      }
      if (response.status >= 500) {
        const retryAfter = Number(response.headers.get('retry-after'));
        // Retry-After 可能上千秒，必须封顶，否则页面会卡死
        const wait = Number.isFinite(retryAfter) && retryAfter > 0
          ? Math.min(retryAfter * 1000, MAX_RETRY_WAIT_MS)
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
      if (error.name === 'AbortError') throw new Error('请求超时，请检查网络后重试');
      lastError = error;
      const parts = String(error.message).split(':');
      if (parts[0] !== 'retryable') throw error;
      await sleep(Number(parts[2]) || 3000 * (attempt + 1));
    }
  }
  if (String(lastError?.message).startsWith('retryable:')) {
    const status = lastError.message.split(':')[1];
    throw new Error(`天气服务暂时不可用（HTTP ${status}），请稍后重试`);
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
      values[start + i] = Number.isFinite(actual) ? actual : 0;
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
