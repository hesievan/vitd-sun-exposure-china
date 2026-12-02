# 晒多久？—— 按今日预报 UV 估算维生素 D 日晒时长

- **在线站点**：https://hesievan.github.io/vitd-sun-exposure-china/
- **源码仓库**：https://github.com/hesievan/vitd-sun-exposure-china

把原本静态的「中国各省份紫外线与维生素 D 合成估算」研究项目，改造成一个**打开网页即可查询**的科普工具：用 Open-Meteo 的**当天真实紫外线（UV）**，按地点和个人情况估算晒太阳合成维生素 D 所需时长。

无需注册、无需 API Key、无后端、永久免费。

## 能做什么

- **单点查询**：输入地点与个人参数（年龄、肤色、**暴露的皮肤部位**、BMI、目标剂量），给出推荐时长区间、今日最佳时段、实际 / 晴空 UV、云量、气温、逐小时 UV 图，以及一步步的计算拆解。地名支持全国 **3200+ 个省 / 市 / 县**（内置索引、输入即联想），未收录的地名再走 Open-Meteo 在线搜索。
- **全国地图**：用全国当日 UV 预报网格渲染等时长分布，配色与分级沿用原 12 月地图，但数据换成当天。采用固定基准口径（400 IU / III–IV 型 / 青年 / 正常体重 / 10% 体表面积），覆盖约 964 个 1° 陆地点，以 IDW 插值与 Albers 等积圆锥投影绘制，标注 36 个城市且自动避让遮挡；右下角含南海诸岛与十段线插图。

## 数据口径：完全按当天真实天气

计算**只使用 Open-Meteo 的实际预报 `uv_index` 的当日最大值**。`uv_index_clear_sky`（晴空 UV）仍展示作参考，但不参与任何计算。

原静态模型的云量因子、气溶胶因子、固定太阳赤纬、省级晴天率**均已移除**；也不取"实际 / 晴空"两者的较大值，避免用理想条件替代实况。

**合成阈值**：UVI < 2.0 时皮肤无法有效合成维生素 D（UVB 被大气吸收，延长日晒无效），工具直接提示口服补充，不输出分钟数。阈值取保守的 2.0，文献常见 3。

UVI→分钟的换算系数 K 由锚点 `(2.5,130.5) / (4,90) / (6,72)` 线性插值得到。K 是经验校准值而非物理模型。

**结果为区间**：显示"约 X–Y 分钟"，下界为模型值，上界按 UV 段取 1.3–1.8 倍，反映模型在低 UVI 段更大的不确定性。

## 为什么和原来的 12 月地图数字不一样

原地图是**冬至日 + 多年平均晴天率 / 气溶胶**的"典型冬日"估算；本工具按**今天真实天气**执行：

- 今天比气候平均更晴朗的地区（如成都、重庆、上海），实际 UV 更高 → 时长更短；
- 今天比气候平均更阴霾的地区（如乌鲁木齐、西宁、兰州），实际 UV 更低 → 时长更长。

因此两套数字不应直接对比，前者是气候平均量级，后者是当日实况。

## 计算方法

```
UVI   = 当天逐小时实际 uv_index 的最大值
K     = 锚点 (2.5,130.5)/(4,90)/(6,72) 线性插值
UVI < 2.0 → 无法合成，不输出时长
有效目标剂量 = 所选剂量 × BMI 剂量倍数
推荐时长   = (K / UVI) × (有效目标剂量 / 400) × 肤色倍数 × 年龄倍数
估算区间   = [推荐时长, 推荐时长 × 不确定度因子（1.3–1.8）]
```

| 参数 | 作用位置 | 取值 |
|---|---|---|
| 肤色 | 时长端 | I 0.7 / II 0.85 / III–IV 1.0 / V 2.5 / VI 4.0 |
| 暴露面积 | 时长端 | 勾选部位累加，因子 = 10 / 实际百分比（默认 10% = 1.0） |
| 年龄 | 时长端 | 连续插值：≤50 岁 1.0 → 65 岁 4.0，之后恒为 4.0（保守上限） |
| BMI | 剂量端 | 偏瘦 1.0 / 正常 1.0 / 超重 1.5 / 肥胖 2.0 / 重度 2.5 |
| 目标剂量 | 剂量端 | 400 / 600 / 1000 IU |

肥胖放在剂量端而非时长端，是因为证据显示肥胖不改变皮肤合成速率，只改变同等合成量进入循环后的血清反应（容积稀释）。

推荐时长超过 90 分钟时，页面仍显示区间，但会提示"单次日晒难以达到该目标，建议口服补充剂并检测血清 25(OH)D"。肤色 × 年龄 × BMI 总倍数超过 8 时，提示"参数组合已超出模型的实证范围"。

18 岁以下模型未校准，页面给出未成年人提示。65 岁以上系数标注为"保守上限"。

## 快速开始

项目是纯静态文件，不需要安装依赖或构建。

```bash
python3 -m http.server 8000
# 浏览器打开 http://localhost:8000
```

或（需要 Node.js 18+）：

```bash
npm run serve
npm test
```

## 部署到 GitHub Pages

仓库已配置好 Actions：

1. 进入仓库 **Settings → Pages**，把 **Build and deployment → Source** 设为 **GitHub Actions**。
2. push 到 `main` 分支后，`.github/workflows/deploy.yml` 先跑测试，再自动部署。
3. `test.yml` 在每次 push / PR 上运行 `npm test`。

## 数据来源

| 用途 | 来源 | 说明 |
|---|---|---|
| 当日 UV 预报 / 天气 | [Open-Meteo Forecast API](https://open-meteo.com/en/docs) | `uv_index`、`uv_index_clear_sky`、`cloud_cover`、`temperature_2m`、`weather_code` |
| 地名兜底 | [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api) | 在线检索，限定中国 |
| 地名索引 | [AreaCity-JsSpider-StatsGov](https://github.com/xiangyuecn/AreaCity-JsSpider-StatsGov)（MIT） | 3219 个省 / 市 / 县名称与中心点，GCJ-02 已转 WGS84，按需加载 |

县级本地索引解决了 Open-Meteo 地名库缺少墨脱、延吉、稻城、平遥等县的问题。

详细系数、文献依据与局限见：

- [docs/PARAMETER_PROPOSAL.md](docs/PARAMETER_PROPOSAL.md) —— 三张系数表与 19 篇参考文献
- [docs/MODEL.md](docs/MODEL.md) —— 计算口径、最佳时段定义、已知局限
- [docs/SPEC.md](docs/SPEC.md) —— 项目规格与已确认决策

## 项目结构

```
index.html                  查询页（含两个视角与工具说明）
assets/css/style.css
assets/js/api.js            Open-Meteo 请求封装
assets/js/model.js          纯计算函数（可 Node 单测）
assets/js/cities.js         47 个常用城市预置坐标
assets/js/admin-places.js   3219 个省 / 市 / 县地名与坐标（按需加载）
assets/js/place-search.js   地名联想与后缀归一化
assets/js/map-grid.js       1° 中国陆地点阵（964 点）
assets/js/map-boundary.js   简化国界与省界
assets/js/map.js            Albers 投影 / IDW 插值 / Canvas 分级设色 / 标注避让
assets/js/map-dashline.js   十段线坐标
assets/js/map-southsea.js   南海诸岛、海南与台湾轮廓
assets/js/main.js           UI 绑定与结果渲染
tests/                      单元测试（node:test）
docs/                       规格、系数提案、计算说明
.github/workflows/          测试与 Pages 部署
日照/                       原研究文献 PDF 与计算说明文档
```

原研究中的文献与说明文档保留在 `日照/`；生成旧地图的脚本、配图与中间数据未随仓库发布。

## 测试

```bash
npm test
```

覆盖合成阈值、K 有界与连续、不确定度因子、年龄连续插值、未成年人判定、BMI、暴露面积反比、全遮蔽、逐小时 UV、可合成小时、最佳时段、区间缩放、护栏与叠加限制、URL 编码、Albers 投影、分级配色、网格数据规模、十段线与南海诸岛数据、县级地名搜索，共 35 项测试。

## 局限与免责声明

本工具是**科普估算工具**，不是医疗建议。所有系数均为估算量级，来自小样本、离体皮肤或口服剂量外推研究；时长与合成量并非严格线性，长时间线性外推会高估实际合成量。未考虑防晒霜、药物与疾病；暴露面积按勾选部位估算，未考虑实际衣物透光等因素。如需判断维生素 D 状态，请咨询医生并检测血清 25(OH)D。

## 许可

MIT —— 见 [LICENSE](LICENSE)。
