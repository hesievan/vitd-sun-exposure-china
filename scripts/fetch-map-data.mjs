/**
 * 预计算全国地图的当日 UV 数据，输出 data/uv-map.json。
 *
 * 为什么需要这个脚本：Open-Meteo 对「多地点请求」按地点数计费，
 * 一次 964 点的地图 = 964 次 API 调用，免费额度 5000/小时只够 5 次。
 * 改成由 CI 定时预计算、前端读静态 JSON，浏览器就不再消耗额度。
 *
 * 当前精度：每 2 个点取 1 个 = 482 点（2° 级）。
 * 调用预算：482 × 8 次/天 ≈ 3856 次，低于 10000/天 与 5000/小时。
 */
import fs from 'node:fs';
import { MAP_GRID } from '../assets/js/map-grid.js';
import { buildBatchForecastUrl } from '../assets/js/api.js';

const BATCH_SIZE = 240;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// 2° 稀疏网格：与前端 GRID_TIERS[1] 一致（482 点）
const POINTS = MAP_GRID.filter((_, i) => i % 2 === 0);

async function fetchChunk(points) {
  const url = buildBatchForecastUrl(points);
  let lastError = '未知错误';
  for (let attempt = 0; attempt < 4; attempt += 1) {
    const res = await fetch(url);
    if (res.ok) return res.json();
    lastError = `HTTP ${res.status}`;
    // 共享 runner IP 可能已被别人打满，等一分钟再试，往往就恢复了
    if (res.status === 429) {
      console.log(`\n  429 限流，等待 60s 后重试（第 ${attempt + 1} 次）`);
      await sleep(60000);
      continue;
    }
    await sleep(3000 * (attempt + 1));
  }
  throw new Error(lastError);
}

const values = new Array(POINTS.length).fill(0);
let date = '';

for (let start = 0; start < POINTS.length; start += BATCH_SIZE) {
  const chunk = POINTS.slice(start, start + BATCH_SIZE);
  process.stdout.write(`获取 ${start + 1}-${start + chunk.length} / ${POINTS.length} … `);
  const data = await fetchChunk(chunk);
  if (!Array.isArray(data)) throw new Error('返回格式异常');
  data.forEach((item, i) => {
    const v = item.daily?.uv_index_max?.[0];
    values[start + i] = Number.isFinite(v) ? v : 0;
  });
  if (!date) date = data[0]?.daily?.time?.[0] || '';
  console.log('ok');
  if (start + BATCH_SIZE < POINTS.length) await sleep(2000);
}

fs.mkdirSync('data', { recursive: true });
fs.writeFileSync(
  'data/uv-map.json',
  JSON.stringify({
    date,
    generatedAt: new Date().toISOString(),
    grid: 'half',
    count: values.length,
    values,
  }),
);
console.log(`已写入 data/uv-map.json：${values.length} 点（2° 网格），日期 ${date}`);
