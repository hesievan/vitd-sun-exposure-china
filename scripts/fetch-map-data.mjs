/**
 * 预计算全国地图的当日 UV 数据，输出 data/uv-map.json。
 *
 * 为什么需要这个脚本：Open-Meteo 对「多地点请求」按地点数计费，
 * 一次 964 点的地图 = 964 次 API 调用，免费额度 5000/小时只够 5 次。
 * 改成由 CI 定时预计算一次、前端读静态 JSON，浏览器就不再消耗额度。
 *
 * 调用预算：964 点 × 每 3 小时一次 = 7712 次/天，低于 10000/天 与 5000/小时。
 */
import fs from 'node:fs';
import { MAP_GRID } from '../assets/js/map-grid.js';
import { buildBatchForecastUrl } from '../assets/js/api.js';

const BATCH_SIZE = 400;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchChunk(points) {
  const url = buildBatchForecastUrl(points);
  for (let attempt = 0; attempt < 3; attempt += 1) {
    const res = await fetch(url);
    if (res.ok) return res.json();
    if (res.status === 429) throw new Error('HTTP 429：本小时额度已用尽，本次跳过');
    await sleep(3000 * (attempt + 1));
  }
  throw new Error('多次重试后仍失败');
}

const values = new Array(MAP_GRID.length).fill(0);
let date = '';

for (let start = 0; start < MAP_GRID.length; start += BATCH_SIZE) {
  const chunk = MAP_GRID.slice(start, start + BATCH_SIZE);
  process.stdout.write(`获取 ${start + 1}-${start + chunk.length} / ${MAP_GRID.length} … `);
  const data = await fetchChunk(chunk);
  if (!Array.isArray(data)) throw new Error('返回格式异常');
  data.forEach((item, i) => {
    const v = item.daily?.uv_index_max?.[0];
    values[start + i] = Number.isFinite(v) ? v : 0;
  });
  if (!date) date = data[0]?.daily?.time?.[0] || '';
  console.log('ok');
  if (start + BATCH_SIZE < MAP_GRID.length) await sleep(1500);
}

fs.mkdirSync('data', { recursive: true });
fs.writeFileSync(
  'data/uv-map.json',
  JSON.stringify({ date, generatedAt: new Date().toISOString(), count: values.length, values }),
);
console.log(`已写入 data/uv-map.json：${values.length} 点，日期 ${date}`);
