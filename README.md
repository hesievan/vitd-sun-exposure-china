# 晒多久？—— 中国实时维生素 D 日晒时长查询

把原本静态的「中国各省份紫外线与维生素 D 合成估算」研究项目，改造成一个**打开网页即可查询**的科普工具。

用户输入地点、年龄、肤色、肥胖情况与目标剂量，工具通过 [Open-Meteo](https://open-meteo.com/) 免费 API 获取当日实时紫外线（UV）与天气，结合文献校准模型，给出：

- 今日推荐晒太阳时长（分钟）
- 今日最佳晒太阳时段
- 当前 / 晴空 / 峰值 UV、云量、气温、逐小时 UV 图
- 计算过程拆解与明确的"非医疗建议"声明

**无需注册、无需 API Key、无后端、永久免费。**

## 两个视角

顶部可切换：

- **单点查询**：输入地点与个人参数，得到该地的时长、最佳时段与天气。地名支持全国 **3200+ 个省 / 市 / 县**（内置索引、输入即联想，首次输入时才加载），未收录的地名再走 Open-Meteo 在线搜索。
- **全国地图**：用当天实时 UV 网格渲染全国等时长分布，与附件中的 12 月地图同款配色与分级，但数据换成当天。地图采用固定基准口径（400 IU / III–IV 型 / 青年 / 正常体重 / 10% 体表面积），覆盖约 964 个 1° 陆地点，分批请求（限速 + 429 退避重试）后以 IDW 插值与 Albers 等积圆锥投影绘制，并标注主要城市时长。

## 快速开始

项目是纯静态文件，不需要安装依赖或构建。

```bash
# 本地预览
python3 -m http.server 8000
# 浏览器打开 http://localhost:8000
```

或用 npm 脚本（需要 Node.js 18+）：

```bash
npm run serve
npm test
```

## 部署到 GitHub Pages

1. 把本仓库 push 到你的 GitHub 账号（仓库名任意）。
2. 进入仓库 **Settings → Pages**，把 **Build and deployment → Source** 设为 **GitHub Actions**。
3. push 到 `main` 分支后，`.github/workflows/deploy.yml` 会先跑测试，再自动部署。
4. 部署完成后在 Pages 设置页可以看到访问链接。

`test.yml` 在每次 push / PR 上运行 `npm test`。

## 数据与方法

### 数据来源

| 用途 | API | 说明 |
|---|---|---|
| 实时 UV / 天气 | Open-Meteo Forecast API | `uv_index`、`uv_index_clear_sky`、`cloud_cover`、`temperature_2m`、`weather_code` |
| 地名搜索 | Open-Meteo Geocoding API | 在线兜底，中文检索、限定中国、返回经纬度与海拔 |
| 地名索引 | [AreaCity-JsSpider-StatsGov](https://github.com/xiangyuecn/AreaCity-JsSpider-StatsGov)（MIT） | 3219 个省/市/县名称与中心点，GCJ-02 已转为 WGS84，按需加载 |

县级地名的本地索引解决了 Open-Meteo 地名库缺少墨脱、延吉、稻城、平遥等县的问题；在线服务仍作为未收录地名的兜底。

逐小时取 `max(uv_index, uv_index_clear_sky)`，再取当日最大值作为计算用 UVI；两套序列都在页面上展示。这样不重复叠加原模型的云量/气溶胶衰减，且偏保守（给出更短的时长建议）。

### 计算模型

```
K(UVI) = 72  (UVI≥5) / 90 (3≤UVI<5) / 144 (UVI<3)
有效目标剂量 = 所选剂量 × BMI 剂量倍数
推荐时长 = (K/UVI) × (有效目标剂量/400) × 肤色倍数 × 年龄倍数
```

| 参数 | 作用位置 | 取值 |
|---|---|---|
| 肤色 | 时长端 | I 0.7 / II 0.85 / III–IV 1.0 / V 2.5 / VI 4.0 |
| 年龄 | 时长端 | <50 1.0 / 50–64 1.3 / 65–79 4.0 / ≥80 4.0 |
| BMI | 剂量端 | 正常 1.0 / 超重 1.5 / 肥胖 2.0 / 重度 2.5 |
| 目标剂量 | 剂量端 | 400 / 600 / 1000 IU |

肥胖放在剂量端而非时长端，是因为证据显示肥胖不改变皮肤合成速率，只改变同等合成量进入循环后的血清反应（容积稀释）。

推荐时长超过 90 分钟时，页面仍显示分钟数，但会醒目提示"单次日晒难以达到该目标，建议口服补充剂并检测血清 25(OH)D"。

详细系数、文献依据与局限见：

- [docs/PARAMETER_PROPOSAL.md](docs/PARAMETER_PROPOSAL.md) —— 三张系数表与 19 篇参考文献
- [docs/MODEL.md](docs/MODEL.md) —— 计算口径、最佳时段定义、已知局限
- [docs/SPEC.md](docs/SPEC.md) —— 项目规格与已确认决策

## 项目结构

```
index.html                  查询页
assets/css/style.css
assets/js/api.js            Open-Meteo 请求封装
assets/js/model.js          纯计算函数（可 Node 单测）
assets/js/cities.js         47 个常用城市预置坐标
assets/js/admin-places.js   3219 个省 / 市 / 县地名与坐标（按需加载）
assets/js/place-search.js   地名联想与后缀归一化
assets/js/map-grid.js       1° 中国陆地点阵（964 点，由边界数据生成）
assets/js/map-boundary.js   简化国界与省界
assets/js/map.js            Albers 投影 / IDW 插值 / Canvas 分级设色
assets/js/main.js           UI 绑定与结果渲染
tests/                      单元测试（node:test）
docs/                       规格、系数提案、计算说明
.github/workflows/          测试与 Pages 部署
日照/                       原研究文献 PDF 与计算说明文档（旧脚本、配图与中间产物未发布）
```

原项目文件位于 `日照/` 目录，本工具只新增实时查询能力，不覆盖、不删除任何原文件。

## 测试

```bash
npm test
```

覆盖 K 分段边界、UVI=0、剂量线性缩放、个人系数乘法、逐小时 UV 合并、最佳时段、URL 编码、90 分钟护栏、批量预报 URL、Albers 投影、分级配色、网格数据规模与县级地名搜索，共 21 项测试。

## 重要免责声明

本工具是**科普估算工具**，不是医疗建议。所有系数均为估算量级，来自小样本、离体皮肤或口服剂量外推研究；时长与合成量并非严格线性，长时间线性外推会高估实际合成量。未考虑防晒霜、衣物遮挡、暴露面积差异、药物与疾病等因素。如需判断维生素 D 状态，请咨询医生并检测血清 25(OH)D。

## 许可

MIT —— 见 [LICENSE](LICENSE)。
