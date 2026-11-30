import json
import math
import os
import re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.path import Path
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.font_manager import FontProperties, fontManager

BASE_DIR = "/Users/hesi/.gemini/antigravity/brain/688db8d8-96e8-42bc-9f29-6be642280b73"
SCRATCH = f"{BASE_DIR}/scratch"

font_candidates_reg = [
    "/Users/hesi/Library/Fonts/SourceHanSansSC-Medium.otf",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]
font_candidates_bold = [
    "/Users/hesi/Library/Fonts/AlibabaPuHuiTi-3-65-Medium.ttf",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
]

def pick_font(paths):
    for p in paths:
        if os.path.exists(p):
            try:
                fontManager.addfont(p)
                return FontProperties(fname=p)
            except Exception:
                pass
    return FontProperties()

FP_REG = pick_font(font_candidates_reg)
FP_BOLD = pick_font(font_candidates_bold)

LAT1, LAT2, LAT0, LON0 = map(math.radians, [25.0, 47.0, 35.0, 105.0])
R_KM = 6371.0
N_ALBERS = 0.5 * (math.sin(LAT1) + math.sin(LAT2))
C_ALBERS = math.cos(LAT1) ** 2 + 2.0 * N_ALBERS * math.sin(LAT1)
RHO0 = math.sqrt(C_ALBERS - 2.0 * N_ALBERS * math.sin(LAT0)) / N_ALBERS

def albers(lon_deg, lat_deg):
    lon = np.radians(lon_deg)
    lat = np.radians(lat_deg)
    theta = N_ALBERS * (lon - LON0)
    rho = np.sqrt(np.maximum(C_ALBERS - 2.0 * N_ALBERS * np.sin(lat), 1e-12)) / N_ALBERS
    return R_KM * rho * np.sin(theta), R_KM * (RHO0 - rho * np.cos(theta))

d = np.load(f"{SCRATCH}/data/china_vitd_grid.npz")
lons, lats, ELEV, MASK, S_grid, A_grid = d["lons"], d["lats"], d["elev"], d["mask"], d["S"], d["A"]
LON, LAT = np.meshgrid(lons, lats)

def smooth2d(arr, k=1):
    weights = np.array([1.0, 2.0, 1.0]) / 4.0
    out = arr.copy()
    for _ in range(k):
        tmp = np.pad(out, ((0, 0), (1, 1)), mode="edge")
        out = weights[0]*tmp[:, :-2] + weights[1]*tmp[:, 1:-1] + weights[2]*tmp[:, 2:]
        tmp = np.pad(out, ((1, 1), (0, 0)), mode="edge")
        out = weights[0]*tmp[:-2, :] + weights[1]*tmp[1:-1, :] + weights[2]*tmp[2:, :]
    return out

ELEV_s = smooth2d(ELEV, k=2)
delta = -23.3
h_deg = 90.0 - np.abs(LAT - delta)
uvi_clear = 15.45 * (np.sin(np.radians(h_deg)) ** 1.058)
elev_factor = 1.0 + 0.107 * (ELEV_s / 1000.0)
plateau_factor = 1.0 + 0.15 * np.clip((ELEV_s - 2400.0) / 200.0, 0.0, 1.0)
cloud_factor = 0.85 * S_grid + 0.10
uvi_eff = smooth2d(uvi_clear * elev_factor * A_grid * cloud_factor * plateau_factor, k=1)
X_grid, Y_grid = albers(LON, LAT)

with open(f"{SCRATCH}/data/china_full.json") as f:
    china_full = json.load(f)

def iter_polys(geom):
    if geom["type"] == "Polygon":
        yield geom["coordinates"]
    elif geom["type"] == "MultiPolygon":
        for p in geom["coordinates"]:
            yield p

def wrap_cjk(text, max_units=47.0):
    tokens = re.findall(r"[A-Za-z0-9.\-–]+|[\u4e00-\u9fff()（）'\"“”，。、：；%]+|.", text)
    units = []
    for tok in tokens:
        if re.match(r"^[A-Za-z0-9.\-–]+$", tok):
            units.append(tok)
        else:
            for ch in tok:
                if ch in "，。、：；%％’”'）)" and units:
                    units[-1] += ch
                else:
                    units.append(ch)
    lines, cur, cur_w = [], "", 0.0
    for u in units:
        uw = sum(0.54 if ord(c) < 128 else 1.0 for c in u)
        if cur and cur_w + uw > max_units:
            lines.append(cur)
            cur = u.lstrip()
            cur_w = sum(0.54 if ord(c) < 128 else 1.0 for c in cur)
        else:
            cur += u
            cur_w += uw
    if cur:
        lines.append(cur)
    return "\n".join(lines)

REGIONS = [
    {
        "slug": "north_china",
        "title": "12月华北地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖5省市：北京 · 天津 · 河北 · 山西 · 内蒙古",
        "adcodes": {"110000", "120000", "130000", "140000", "150000"},
        "cities": [
            ("北京", 116.41, 39.90, -70, 55, "right", "bottom"),
            ("天津", 117.20, 39.08, 75, -45, "left", "top"),
            ("石家庄", 114.51, 38.04, -75, -35, "right", "top"),
            ("唐山", 118.18, 39.63, 75, 45, "left", "bottom"),
            ("张家口", 114.88, 40.82, -75, 65, "right", "bottom"),
            ("太原", 112.55, 37.87, -75, 35, "right", "bottom"),
            ("大同", 113.30, 40.08, -75, 50, "right", "bottom"),
            ("运城", 111.01, 35.03, -70, -45, "right", "top"),
            ("呼和浩特", 111.75, 40.84, -80, 65, "right", "bottom"),
            ("包头", 109.84, 40.66, -80, -45, "right", "top"),
            ("呼伦贝尔", 119.77, 49.21, -80, -45, "right", "top"),
        ],
        "summary": "晋陕蒙高原干燥晴朗区（太原、大同、运城、呼和浩特、包头、张家口）靠高晴天率维持 23–28 分钟达标窗口；京津冀平原与内蒙古东北部均跌破 UVI=3 断崖（50–80+ 分钟），建议直接补剂。"
    },
    {
        "slug": "northeast_china",
        "title": "12月东北地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖3省：辽宁 · 吉林 · 黑龙江",
        "adcodes": {"210000", "220000", "230000"},
        "cities": [
            ("沈阳", 123.43, 41.80, -75, 45, "right", "bottom"),
            ("大连", 121.61, 38.91, 75, -40, "left", "top"),
            ("丹东", 124.38, 40.12, 75, -35, "left", "top"),
            ("长春", 125.32, 43.82, -75, 45, "right", "bottom"),
            ("吉林", 126.55, 43.84, 75, -30, "left", "top"),
            ("延吉", 129.51, 42.91, 75, -35, "left", "top"),
            ("哈尔滨", 126.64, 45.76, 75, 45, "left", "bottom"),
            ("齐齐哈尔", 123.92, 47.35, -75, 45, "right", "bottom"),
            ("漠河", 122.54, 52.97, 75, -40, "left", "top"),
        ],
        "summary": "东北三省全境正午 UVI 均低于 2.6（沈阳 59'、大连 54'、长春 68'、哈尔滨 82'、漠河 110'），叠加12月严寒户外皮肤暴露面积受限，靠日晒极难合成足量维生素D，建议每日口服 400 IU 补充剂。"
    },
    {
        "slug": "east_china",
        "title": "12月华东地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖8省市：上海 · 江苏 · 浙江 · 安徽 · 福建 · 江西 · 山东 · 台湾",
        "adcodes": {"310000", "320000", "330000", "340000", "350000", "360000", "370000", "710000"},
        "cities": [
            ("上海", 121.47, 31.23, 75, 25, "left", "bottom"),
            ("南京", 118.80, 32.06, -75, 45, "right", "bottom"),
            ("苏州", 120.58, 31.30, -75, -30, "right", "top"),
            ("徐州", 117.18, 34.26, -75, 40, "right", "bottom"),
            ("杭州", 120.15, 30.27, 75, -25, "left", "top"),
            ("宁波", 121.55, 29.87, 75, -55, "left", "top"),
            ("温州", 120.70, 27.99, 75, -35, "left", "top"),
            ("合肥", 117.23, 31.82, -75, -30, "right", "top"),
            ("黄山", 118.17, 30.13, -75, 30, "right", "bottom"),
            ("芜湖", 118.38, 31.33, 70, 30, "left", "bottom"),
            ("福州", 119.31, 26.08, 75, 30, "left", "bottom"),
            ("厦门", 118.09, 24.48, 75, -35, "left", "top"),
            ("泉州", 118.68, 24.87, 80, -10, "left", "center"),
            ("南昌", 115.86, 28.68, -70, 35, "right", "bottom"),
            ("赣州", 114.93, 25.85, -70, -40, "right", "top"),
            ("九江", 116.00, 29.71, -70, 50, "right", "bottom"),
            ("济南", 117.00, 36.67, -75, 40, "right", "bottom"),
            ("青岛", 120.38, 36.07, 75, 35, "left", "bottom"),
            ("烟台", 121.45, 37.46, 75, 45, "left", "bottom"),
            ("台北", 121.51, 25.04, 70, 45, "left", "bottom"),
            ("高雄", 120.31, 22.62, -70, -40, "right", "top"),
        ],
        "summary": "UVI=3 断崖线横穿皖南—浙北—苏南一线：台湾（14–18'）、福建（20'）、江西（22–26'）及浙南均在高效区；上海、苏北、安徽大部及山东全境（48–52'）已跨过断崖线。"
    },
    {
        "slug": "central_china",
        "title": "12月华中地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖3省：河南 · 湖北 · 湖南",
        "adcodes": {"410000", "420000", "430000"},
        "cities": [
            ("郑州", 113.67, 34.76, 75, 45, "left", "bottom"),
            ("洛阳", 112.45, 34.62, -75, 45, "right", "bottom"),
            ("南阳", 112.53, 32.99, -75, -35, "right", "top"),
            ("武汉", 114.30, 30.58, 75, 35, "left", "bottom"),
            ("宜昌", 111.29, 30.69, -75, 45, "right", "bottom"),
            ("恩施", 109.49, 30.27, -75, -45, "right", "top"),
            ("长沙", 112.98, 28.19, 75, 35, "left", "bottom"),
            ("张家界", 110.48, 29.12, -75, 50, "right", "bottom"),
            ("郴州", 113.01, 25.77, 75, -45, "left", "top"),
        ],
        "summary": "华中三省整体紧贴 UVI=3.0 效率断崖临界线：湘南郴州（22'）最稳妥，长沙、武汉、郑州、洛阳正午晴好时需 26–30 分钟，若遇薄霾或山地云雾则易跨过断崖升至 50 分钟左右。"
    },
    {
        "slug": "south_china",
        "title": "12月华南地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖5省区：广东 · 广西 · 海南 · 香港 · 澳门",
        "adcodes": {"440000", "450000", "460000", "810000", "820000"},
        "cities": [
            ("广州", 113.28, 23.13, -75, 55, "right", "bottom"),
            ("深圳", 114.06, 22.54, 75, 40, "left", "bottom"),
            ("湛江", 110.36, 21.27, -75, -40, "right", "top"),
            ("香港", 114.17, 22.32, 80, -35, "left", "top"),
            ("澳门", 113.54, 22.19, -75, -55, "right", "top"),
            ("南宁", 108.37, 22.82, -75, 45, "right", "bottom"),
            ("桂林", 110.29, 25.27, -70, 55, "right", "bottom"),
            ("柳州", 109.41, 24.33, -75, 20, "right", "bottom"),
            ("海口", 110.33, 20.03, 75, 35, "left", "bottom"),
            ("三亚", 109.51, 18.25, 75, -35, "left", "top"),
            ("琼海", 110.47, 19.26, 75, -10, "left", "center"),
        ],
        "summary": "华南全境位于 UVI=3 断崖线以南，12月正午依然是全国最舒适的高效合成区：海南（13–14'）、粤港澳大湾区与桂南（20–21'）、桂北（22–24'）均可在半小时内轻松达标。"
    },
    {
        "slug": "southwest_china",
        "title": "12月西南地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖5省市区：重庆 · 四川 · 贵州 · 云南 · 西藏",
        "adcodes": {"500000", "510000", "520000", "530000", "540000"},
        "cities": [
            ("拉萨", 91.13, 29.66, 0, 95, "center", "bottom"),
            ("林芝", 94.36, 29.65, 85, -45, "left", "top"),
            ("日喀则", 88.88, 29.27, -85, -45, "right", "top"),
            ("成都", 104.07, 30.66, 75, 65, "left", "bottom"),
            ("康定", 101.96, 30.05, -90, 45, "right", "bottom"),
            ("西昌", 102.26, 27.88, -90, -35, "right", "top"),
            ("重庆", 106.50, 29.53, 85, -30, "left", "top"),
            ("贵阳", 106.63, 26.65, 80, -35, "left", "top"),
            ("遵义", 106.93, 27.71, 80, 35, "left", "bottom"),
            ("毕节", 105.29, 27.30, -80, -45, "right", "top"),
            ("昆明", 102.71, 25.04, 80, -45, "left", "top"),
            ("丽江", 100.23, 26.86, -90, 50, "right", "bottom"),
            ("西双版纳", 100.80, 22.01, -80, -45, "right", "top"),
        ],
        "summary": "西南地形与气候反差全国最大：西藏（7–8'）、川西攀西（11–14'）、云南全境（10–13'）效率极高；贵州处于 24–28 分钟过渡带；四川盆地（成都 65'、重庆 68'）因云雾低晴天率需超 1 小时。"
    },
    {
        "slug": "northwest_china",
        "title": "12月西北地区晒太阳 400 IU 等时长地图",
        "subtitle": "覆盖5省区：陕西 · 甘肃 · 青海 · 宁夏 · 新疆",
        "adcodes": {"610000", "620000", "630000", "640000", "650000"},
        "cities": [
            ("西安", 108.95, 34.26, 75, 45, "left", "bottom"),
            ("延安", 109.49, 36.60, 75, 55, "left", "bottom"),
            ("汉中", 107.02, 33.07, -75, -45, "right", "top"),
            ("兰州", 103.82, 36.06, 75, -35, "left", "top"),
            ("敦煌", 94.66, 40.14, -75, 55, "right", "bottom"),
            ("天水", 105.72, 34.58, 75, -45, "left", "top"),
            ("西宁", 101.78, 36.62, -80, 55, "right", "bottom"),
            ("格尔木", 94.90, 36.40, -80, -45, "right", "top"),
            ("玉树", 97.01, 33.00, -80, -45, "right", "top"),
            ("银川", 106.23, 38.49, -75, 55, "right", "bottom"),
            ("中卫", 105.20, 37.50, -80, 20, "right", "bottom"),
            ("石嘴山", 106.38, 39.02, 75, 55, "left", "bottom"),
            ("乌鲁木齐", 87.62, 43.79, 0, 85, "center", "bottom"),
            ("喀什", 75.99, 39.47, 75, 50, "left", "bottom"),
            ("伊宁", 81.32, 43.92, -75, 50, "right", "bottom"),
        ],
        "summary": "西北高原海拔与高晴天率显著抵消了高纬度影响：青海（玉树 9'、格尔木 12'、西宁 13'）与南疆（喀什 19'）高效达标；宁夏、甘肃与关中（20–26'）正午晴朗时亦可维持 30 分钟内合成。"
    },
]

levels = [0.0, 1.92, 2.40, 3.00, 4.091, 5.00, 7.20, 20.0]
colors = ["#233B61", "#3E6796", "#6B95BA", "#99C4AE", "#F3C552", "#F08919", "#D4430E"]
cmap = ListedColormap(colors)
norm = BoundaryNorm(levels, cmap.N)
pts_flat = np.column_stack([X_grid.ravel(), Y_grid.ravel()])

for reg in REGIONS:
    reg_mask_flat = np.zeros(pts_flat.shape[0], dtype=bool)
    all_px, all_py = [], []
    target_rings = []
    for feat in china_full["features"]:
        adcode = str(feat["properties"].get("adcode", ""))
        if adcode not in reg["adcodes"]:
            continue
        for poly in iter_polys(feat["geometry"]):
            outer = np.array(poly[0])
            px, py = albers(outer[:, 0], outer[:, 1])
            verts = np.column_stack([px, py])
            target_rings.append(verts)
            all_px.append(px); all_py.append(py)
            path = Path(verts)
            reg_mask_flat |= path.contains_points(pts_flat)

    reg_mask = reg_mask_flat.reshape(X_grid.shape) & MASK
    uvi_reg = np.where(reg_mask, uvi_eff, np.nan)

    px_cat = np.concatenate(all_px); py_cat = np.concatenate(all_py)
    w_raw = px_cat.max() - px_cat.min()
    h_raw = py_cat.max() - py_cat.min()
    pad_x = max(w_raw * 0.14, 140.0)
    pad_y = max(h_raw * 0.14, 140.0)
    x_min_m, x_max_m = px_cat.min() - pad_x, px_cat.max() + pad_x
    y_min_m, y_max_m = py_cat.min() - pad_y, py_cat.max() + pad_y

    target_aspect = (0.91 * 9.0) / (0.555 * 12.0)
    cur_w, cur_h = x_max_m - x_min_m, y_max_m - y_min_m
    if cur_w / cur_h < target_aspect:
        new_w = cur_h * target_aspect
        mid_x = 0.5 * (x_min_m + x_max_m)
        x_min_m, x_max_m = mid_x - 0.5 * new_w, mid_x + 0.5 * new_w
    else:
        new_h = cur_w / target_aspect
        mid_y = 0.5 * (y_min_m + y_max_m)
        y_min_m, y_max_m = mid_y - 0.5 * new_h, mid_y + 0.5 * new_h

    BG, CARD_BG, INK, MUTED, CLIFF_RED = "#F6F3EC", "#FFFFFF", "#1B212C", "#5C6470", "#D62828"
    fig = plt.figure(figsize=(9, 12), dpi=250, facecolor=BG)

    ax_hdr = fig.add_axes([0.045, 0.855, 0.91, 0.125], facecolor=BG)
    ax_hdr.set_xlim(0, 1); ax_hdr.set_ylim(0, 1); ax_hdr.axis("off")
    ax_hdr.add_patch(patches.FancyBboxPatch(
        (0.0, 0.77), 0.64, 0.18, boxstyle="round,pad=0.01,rounding_size=0.08",
        facecolor="#EBE4D5", edgecolor="#D6CBB4", linewidth=0.8
    ))
    ax_hdr.text(0.018, 0.86, f"12月冬至期区域详图 · {reg['subtitle']}", fontproperties=FP_BOLD, fontsize=8.4, color="#6A4E23", va="center")
    ax_hdr.text(1.0, 0.86, "小红书科普图卡 · 独立区域版", fontproperties=FP_REG, fontsize=8.4, color=MUTED, va="center", ha="right")
    ax_hdr.text(0.0, 0.48, reg["title"], fontproperties=FP_BOLD, fontsize=21.0, color=INK, va="center")

    badges = [
        ("12月正午直射（δ=-23.3°）", "#FFF2DA", "#A85D00", "#E8B872"),
        ("10%体表面积（面+手背）", "#EBF4EE", "#226045", "#8AC0A4"),
        ("东亚中等肤色（III–IV型）", "#ECF1F8", "#2B4D7A", "#8FAAD0"),
        ("红虚线为 UVI=3 效率断崖", "#FCECE9", "#9E251B", "#DF968E"),
    ]
    x_cur = 0.0
    for label, bg_c, fg_c, ed_c in badges:
        w_est = sum(0.0085 if ord(c) < 128 else (0.012 if c in "（）：–=-°" else 0.0168) for c in label) + 0.023
        ax_hdr.add_patch(patches.FancyBboxPatch(
            (x_cur, 0.06), w_est, 0.20, boxstyle="round,pad=0.004,rounding_size=0.05",
            facecolor=bg_c, edgecolor=ed_c, linewidth=0.6
        ))
        ax_hdr.text(x_cur + w_est/2, 0.16, label, fontproperties=FP_BOLD, fontsize=7.8, color=fg_c, va="center", ha="center")
        x_cur += w_est + 0.010

    ax_map = fig.add_axes([0.045, 0.285, 0.91, 0.555], facecolor="#EAE6DC")
    for sp in ax_map.spines.values():
        sp.set_edgecolor("#D4CEC2"); sp.set_linewidth(1.0)
    ax_map.set_xlim(x_min_m, x_max_m)
    ax_map.set_ylim(y_min_m, y_max_m)
    ax_map.set_xticks([]); ax_map.set_yticks([])

    ax_map.contourf(X_grid, Y_grid, uvi_reg, levels=levels, cmap=cmap, norm=norm, antialiased=True, zorder=3)
    sub_levels = [1.92, 2.40, 4.091, 5.00, 7.20]
    cs = ax_map.contour(X_grid, Y_grid, uvi_reg, levels=sub_levels, colors="#FFFFFF", linewidths=0.75, alpha=0.68, zorder=4)
    fmt_map = {7.20: "10'", 5.00: "14'", 4.091: "22'", 2.40: "60'", 1.92: "75'"}
    clabels = ax_map.clabel(cs, levels=sub_levels, fmt=fmt_map, inline=True, inline_spacing=3, fontsize=7.2)
    for txt in clabels:
        txt.set_fontproperties(FP_BOLD)
        txt.set_color("#222831")
        txt.set_bbox(dict(boxstyle="round,pad=0.12,rounding_size=0.2", facecolor="#FFFFFF", edgecolor="none", alpha=0.80))
        txt.set_zorder(9)

    ax_map.contour(X_grid, Y_grid, uvi_reg, levels=[3.00], colors="#FFFFFF", linewidths=3.4, alpha=0.92, zorder=5)
    ax_map.contour(X_grid, Y_grid, uvi_reg, levels=[3.00], colors=CLIFF_RED, linewidths=1.9, linestyles="--", zorder=6)

    for verts in target_rings:
        ax_map.plot(verts[:, 0], verts[:, 1], color="#1F2937", linewidth=1.15, alpha=0.88, zorder=7.5)

    scale = (x_max_m - x_min_m) / 1800.0
    for name, clon, clat, dx_raw, dy_raw, ha, va in reg["cities"]:
        ix = np.argmin(np.abs(lons - clon))
        iy = np.argmin(np.abs(lats - clat))
        u = float(uvi_eff[iy, ix])
        k = 72.0 if u >= 5.0 else (90.0 if u >= 3.0 else 144.0)
        t_val = int(round(k / max(u, 0.1)))
        style = "sun" if u >= 4.0 else ("mid" if u >= 3.0 else "cold")
        cx, cy = albers(clon, clat)
        dx_km, dy_km = dx_raw * scale, dy_raw * scale

        dot_fc = "#FFF7E6" if style == "sun" else ("#FFFFFF" if style == "mid" else "#E6F0FA")
        dot_ec = "#9C2B07" if style == "sun" else ("#374151" if style == "mid" else "#1D3557")
        ax_map.scatter([cx], [cy], s=34, facecolor=dot_fc, edgecolor=dot_ec, linewidth=1.3, zorder=11)
        ax_map.plot([cx, cx + dx_km * 0.72], [cy, cy + dy_km * 0.72], color="#2D333B", linewidth=0.85, alpha=0.72, zorder=10)

        t_col, b_fc, b_ec = (
            ("#7C1D05", "#FFF6E5", "#E89B48") if style == "sun"
            else (("#142B47", "#EDF4FC", "#6B90B8") if style == "cold" else ("#1F2937", "#FAF8F2", "#B8B2A6"))
        )
        ax_map.text(
            cx + dx_km, cy + dy_km, f"{name} {t_val}'",
            fontproperties=FP_BOLD, fontsize=8.0, color=t_col, ha=ha, va=va, zorder=12,
            bbox=dict(boxstyle="round,pad=0.22,rounding_size=0.25", facecolor=b_fc, edgecolor=b_ec, linewidth=0.8, alpha=0.95)
        )

    ax_leg = fig.add_axes([0.045, 0.180, 0.91, 0.090], facecolor=CARD_BG)
    ax_leg.set_xlim(0, 1); ax_leg.set_ylim(0, 1); ax_leg.set_xticks([]); ax_leg.set_yticks([])
    for sp in ax_leg.spines.values():
        sp.set_edgecolor("#DFD9CC"); sp.set_linewidth(0.9)
    ax_leg.text(0.018, 0.82, "400 IU 合成耗时分级", fontproperties=FP_BOLD, fontsize=9.8, color=INK, va="center")
    ax_leg.text(0.982, 0.82, "注：UVI=3.0 为合成效率断崖（30'→48' 跳变）", fontproperties=FP_REG, fontsize=7.6, color=MUTED, va="center", ha="right")

    seg_specs = [
        ("≤10'", "UVI≥7.2", "#D4430E", "#FFFFFF", "极易"),
        ("10–14'", "UVI 5–7.2", "#F08919", "#FFFFFF", "容易"),
        ("18–22'", "UVI 4.1–5", "#F3C552", "#4E3400", "可行"),
        ("22–30'", "UVI 3–4.1", "#99C4AE", "#173D2B", "需坚持"),
        ("48–60'", "UVI 2.4–3", "#6B95BA", "#FFFFFF", "困难"),
        ("60–75'", "UVI 1.9–2.4", "#3E6796", "#FFFFFF", "极难"),
        (">75'", "UVI<1.9", "#233B61", "#FFFFFF", "晒不出"),
    ]
    x0, bw, gap, cliff_gap = 0.018, 0.123, 0.006, 0.042
    for idx, (dur_lbl, uvi_lbl, bg_c, fg_c, tag_lbl) in enumerate(seg_specs):
        if idx == 4:
            cx_div = x0 + cliff_gap * 0.42
            ax_leg.plot([cx_div, cx_div], [0.16, 0.68], color=CLIFF_RED, linewidth=1.8, linestyle="--")
            ax_leg.text(cx_div, 0.06, "断崖", fontproperties=FP_BOLD, fontsize=7.2, color=CLIFF_RED, ha="center", va="center")
            x0 += cliff_gap
        ax_leg.add_patch(patches.FancyBboxPatch((x0, 0.34), bw, 0.31, boxstyle="round,pad=0.002,rounding_size=0.025", facecolor=bg_c, edgecolor="none"))
        ax_leg.text(x0 + bw/2, 0.495, f"{dur_lbl} · {tag_lbl}", fontproperties=FP_BOLD, fontsize=8.3, color=fg_c, ha="center", va="center")
        ax_leg.text(x0 + bw/2, 0.18, uvi_lbl, fontproperties=FP_REG, fontsize=7.3, color=MUTED, ha="center", va="center")
        x0 += bw + gap

    ax_note = fig.add_axes([0.045, 0.048, 0.91, 0.118], facecolor="#FFFDF9")
    ax_note.set_xlim(0, 1); ax_note.set_ylim(0, 1); ax_note.set_xticks([]); ax_note.set_yticks([])
    for sp in ax_note.spines.values():
        sp.set_edgecolor("#DFD9CC"); sp.set_linewidth(0.9)
    ax_note.add_patch(patches.Rectangle((0, 0), 0.012, 1, facecolor="#D4430E", edgecolor="none"))
    ax_note.text(0.032, 0.78, "区域日晒核心结论", fontproperties=FP_BOLD, fontsize=9.6, color=INK, va="center")
    ax_note.text(0.032, 0.56, wrap_cjk(reg["summary"], max_units=47.0), fontproperties=FP_REG, fontsize=8.2, color="#2D3440", va="top", linespacing=1.42)

    fig.text(0.045, 0.022, "模型依据：V5.1 紫外线模型 (12月冬至期 δ=-23.3°，高原>2500m 低臭氧×1.15，K=72/90/144) · 高程：AWS Terrarium DEM", fontproperties=FP_REG, fontsize=7.0, color="#7A7F88")
    out_file = f"{BASE_DIR}/dec_vitd_{reg['slug']}_v2_xhs.png"
    fig.savefig(out_file, dpi=250, facecolor=BG)
    plt.close(fig)
    print("Saved:", out_file)
