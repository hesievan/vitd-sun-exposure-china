/** 本地行政区划地名搜索：省 / 市 / 县三级，覆盖 Open-Meteo 缺失的县级地名。 */
import { ADMIN_PLACES } from './admin-places.js';

const SUFFIXES = ['自治县', '自治旗', '特别行政区', '地区', '林区', '县', '市', '区', '旗'];

/** 去掉行政后缀，方便 "墨脱" 匹配 "墨脱县"。 */
export function normalizePlaceName(name) {
  let result = String(name ?? '').trim();
  for (const suffix of SUFFIXES) {
    if (result.length > suffix.length && result.endsWith(suffix)) {
      result = result.slice(0, -suffix.length);
      break;
    }
  }
  return result;
}

export function searchPlaces(query, limit = 8) {
  const q = normalizePlaceName(query);
  if (q.length < 2) return [];
  const exact = [];
  const prefix = [];
  const contains = [];
  ADMIN_PLACES.forEach(([name, province, city, lat, lon, level]) => {
    const normalized = normalizePlaceName(name);
    const item = { name, province, city, lat, lon, level };
    if (normalized === q) exact.push(item);
    else if (normalized.startsWith(q)) prefix.push(item);
    else if (normalized.includes(q)) contains.push(item);
  });
  return exact.concat(prefix, contains).slice(0, limit);
}
