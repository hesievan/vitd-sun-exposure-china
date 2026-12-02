# Spec: 中国晒太阳合成维生素 D 日晒时长查询工具

> 状态：IMPLEMENT 阶段 · 三项个人参数系数已由用户确认（2026-11-30）
> 规格文档是源码的一部分；任何系数或口径变更必须先改本文档再改代码。

## 1. Objective

把当前静态研究项目（`vitd_china_dec_project`）改造成一个可通过 GitHub Pages 访问的网页工具。用户选择地点、填写年龄/肤色/肥胖情况、选择目标剂量后，工具调用免费天气 API 获取**当日 UV 预报与天气**，给出：

1. 今日推荐晒太阳时长（分钟）；
2. 今日最佳晒太阳时段；
3. 预报 UV 指数、晴空 UV（参考）、云量、天气与温度；
4. 明确的"估算值、非医疗建议"声明与计算口径说明。

用户是普通公众与科普读者；成功标准是"打开链接即可查询、结果可解释、来源可追溯、仓库可一键部署"。

## 2. 已确认决策（用户 2026-11-30 确认）

| 项 | 决策 |
|---|---|
| 架构 | 纯静态前端 + Open-Meteo，部署 GitHub Pages，无服务器、无 API Key |
| 产品形态 | 查询页：时长 + 最佳时段 + 天气；不做交互式地图，保留静态地图与文献 |
| 目标剂量 | 用户可选 400 / 600 / 1000 IU |
| 全国地图 | 新增第二视角：当日预报数据、固定基准口径、1° 网格（用户 2026-11-30 确认） |
| 交付范围 | 完整仓库：页面 + README + LICENSE + 测试 + CI |
| 肤色系数 | I 0.7、II 0.85、III/IV 1.0、V 2.5、VI 4.0 |
| 年龄系数 | <50 1.0、50–64 1.3、65–79 **4.0**、≥80 **4.0** |
| 肥胖系数 | 剂量端上调并与所选剂量叠加：正常 1.0、超重 1.5、肥胖 2.0、重度 2.5 |
| 结果护栏 | >90 分钟时仍显示区间，但醒目提示"建议口服补充并检测 25(OH)D" |
| 合成阈值 | UVI < 2.0 不输出时长，提示无法合成（2026-12-02 审查新增） |
| 暴露面积 | 用户勾选暴露部位，因子 = 10 / 实际百分比（默认面部+双手 = 10%） |
| 地图要素 | 右下角南海诸岛 + 十段线；36 城市标注贪心避让 |
| 年龄插值 | 50→65 岁连续插值至 4.0，消除生日阶跃（2026-12-02 审查新增） |
| 结果形式 | 估算区间 [模型值, 模型值×不确定度因子]（2026-12-02 审查新增） |
| UV 口径 | 只用实际 `uv_index` 计算；`uv_index_clear_sky` 仅展示参考 |

**关于 ≥80 岁**：用户明确要求 65–79 岁改为 4.0，其余沿用；但原推荐的 ≥80 岁为 2.5 会造成年龄倒挂，故实现时统一取 4.0。此为有意的偏离，已在此记录。

## 3. Tech Stack

- 原生 HTML / CSS / JavaScript（ES Modules），无构建步骤、无运行时依赖。
- Node.js 仅用于测试（`node:test`）与本地静态服务（`python3 -m http.server` 亦可）。
- 部署：GitHub Actions `configure-pages` / `upload-pages-artifact` / `deploy-pages`。
- 数据：Open-Meteo Forecast API + Geocoding API（非商业用途免费，无需 Key）。

## 4. 数据接口

### 4.1 地名搜索

```
https://geocoding-api.open-meteo.com/v1/search?name=北京&count=10&language=zh&countryCode=CN&format=json
```

返回 `latitude` / `longitude` / `elevation` / `timezone` / `admin1` 等。已实测中文查询可用。

### 4.2 当日天气与 UV 预报

```
https://api.open-meteo.com/v1/forecast
  ?latitude=39.9&longitude=116.4
  &hourly=uv_index,uv_index_clear_sky,cloud_cover,temperature_2m,weather_code
  &daily=uv_index_max,sunrise,sunset
  &timezone=auto&forecast_days=1
```

文档定义：`uv_index` 为**前一小时平均**，`uv_index_clear_sky` 假设无云；`uv_index_max` 为日最大值。

**UV 口径决策（2026-11-30 修订）**：只用逐小时 `uv_index` 的当日最大值作为计算用 UVI；`uv_index_clear_sky` 仍展示但不参与计算。不叠加原模型的云量/气溶胶衰减，也不取两者较大值。

### 4.3 UApiPro

前端不内置任何密钥。若将来接入需 Key 的 API，须通过独立后端代理，不在本轮范围。

## 5. 计算模型

### 5.1 基准模型（沿用现有项目）

```
UVI 系数 K：锚点 (2.5,130.5) / (4,90) / (6,72) 线性插值，UVI≥6 钳制
UVI < 2.0：无法合成，不计算
t_400 = K / UVI   （分钟，东亚中等肤色、8–10% 体表面积）
```

### 5.2 按日预报改造

用 Open-Meteo 的逐小时 UV 取代原模型中"固定月份赤纬 + 省级晴天率 + 气溶胶"的静态 UVI 计算，其余文献校准口径保留。

### 5.3 个人参数

```
有效目标剂量 = 用户选择剂量 × 肥胖剂量倍数
推荐时长 = (K / UVI) × (有效目标剂量 / 400) × 肤色倍数 × 年龄倍数
估算区间 = [推荐时长, 推荐时长 × 不确定度因子]
```

- 肥胖修正放在**剂量端**：证据显示肥胖不改变皮肤合成速率，只改变同等合成量的血清反应（容积稀释）。
- 肤色与年龄倍数乘在时长端。
- UVI < 2.0 时返回"无法有效合成"，minutes 为 null，不返回 NaN / Infinity。
- UVI = 0 时返回"无 UV"。
- 时长 > 90 分钟仍显示区间，但附加口服补充与检测建议。
- 总倍数 > 8 提示超出实证范围；<18 岁提示未成年人未校准；65+ 标注保守上限。

具体系数与文献见 `docs/PARAMETER_PROPOSAL.md`。

## 6. Project Structure

```
index.html                  查询页
assets/css/style.css
assets/js/api.js            Open-Meteo 请求与解析
assets/js/model.js          纯计算函数（可 Node 导入测试）
assets/js/cities.js         常用城市预置列表
assets/js/admin-places.js   3219 个省 / 市 / 县地名索引
assets/js/place-search.js   地名联想与后缀归一化
assets/js/map-grid.js       1° 中国陆地点阵
assets/js/map-boundary.js   简化国界与省界
assets/js/map.js            Albers 投影 / IDW 插值 / Canvas 地图
assets/js/main.js           UI 绑定与渲染
tests/model.test.js         计算单元测试
tests/api.test.js           URL 构造与边界测试
tests/map.test.js           投影 / 配色 / 网格数据测试
tests/place-search.test.js  县级地名搜索测试
package.json                type:module + test 脚本
docs/SPEC.md                本文件
docs/PARAMETER_PROPOSAL.md  文献系数方案（已确认）
docs/MODEL.md               计算方法与局限
日照/                       原文献 PDF 与计算说明文档（旧脚本与配图未发布）
README.md
LICENSE                     MIT
.gitignore
.github/workflows/test.yml
.github/workflows/deploy.yml
```

## 7. Code Style

ES Modules，函数式纯计算与 DOM 渲染分离；命名用英文小驼峰，UI 文案用中文；每个计算函数导出并可单测；注释只写"为什么"，不写"是什么"。

```js
export function recommendMinutes({ uvi, doseIu, skinFactor, ageFactor, obesityFactor }) {
  if (!Number.isFinite(uvi) || uvi <= 0) return null;
  if (uvi >= 6) return 72;
  if (uvi <= 2.5) return 130.5;
  return uvi < 4 ? 130.5 - 27 * (uvi - 2.5) : 90 - 9 * (uvi - 4);
  const effectiveDose = doseIu * obesityFactor;
  return (k / uvi) * (effectiveDose / 400) * skinFactor * ageFactor;
}
```

## 8. Testing Strategy

- `npm test` 覆盖：合成阈值、K 有界与连续、不确定度因子、年龄连续插值、未成年人判定、BMI、逐小时 UV、可合成小时、最佳时段、区间缩放、护栏与叠加限制、URL 编码、Albers 投影、分级配色、网格数据、县级地名搜索。
- CI 在 push / PR 上运行测试；Pages 部署仅在 `main` 通过测试后执行。
- 手工验收：浏览器打开 GitHub Pages 链接，查询北京/成都/拉萨，核对结果、时段与免责声明。

## 9. Boundaries

- **Always**：所有医学数值标注"估算、仅供参考"；参数系数附文献来源；前端不存密钥；输入做边界校验。
- **Ask first**：修改任何文献系数；引入后端或付费 API；移动/删除原项目文件；改变剂量口径。
- **Never**：把估算值写成医疗建议；编造文献数字；把 API Key 提交进仓库。

## 10. Success Criteria

- [ ] `npm test` 全部通过。
- [ ] GitHub Pages 链接可访问，输入城市与参数后返回时长、最佳时段、天气。
- [ ] 400/600/1000 IU 三档均可切换且数值随之变化。
- [ ] 年龄、肤色、BMI 三个参数均实际影响结果。
- [ ] 夜间 / 无 UV 时不出现 NaN 或除零错误。
- [ ] >90 分钟时同时显示区间与补充剂建议。
- [ ] UVI < 2.0 时不显示分钟数，明确提示无法合成。
- [ ] 年龄系数连续，64→65 岁无阶跃。
- [ ] 结果显示为区间而非单一整数。
- [ ] 全国地图视角可切换，964 个网格点加载成功并渲染出等时长地图与图例。
- [ ] 地图加载受限速分批与 429 退避保护，失败时给出可读错误提示。
- [ ] README 含部署、数据口径、局限与文献来源；LICENSE 与 CI 文件齐备。
- [ ] 原文献 PDF 与计算说明文档保留；与实现无关的脚本、配图和中间产物不发布。

## 11. Open Questions

- GitHub 仓库名与远程地址尚未提供——本轮只准备本地可 push 的仓库，不执行 `git push`。
