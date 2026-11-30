import json
import math
import os
import re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.font_manager import FontProperties, fontManager

BASE_DIR = "/Users/hesi/.gemini/antigravity/brain/688db8d8-96e8-42bc-9f29-6be642280b73"
SCRATCH = f"{BASE_DIR}/scratch"

font_candidates_reg = [
    "/Users/hesi/Library/Fonts/SourceHanSansSC-Medium.otf",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
]
font_candidates_bold = [
    "/Users/hesi/Library/Fonts/AlibabaPuHuiTi-3-65-Medium.ttf",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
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
uvi_masked = np.where(MASK, uvi_eff, np.nan)
X_grid, Y_grid = albers(LON, LAT)

with open(f"{SCRATCH}/data/china_full.json") as f:
    china_full = json.load(f)
with open(f"{SCRATCH}/data/china_outline.json") as f:
    china_outline = json.load(f)

def iter_polys(geom):
    if geom["type"] == "Polygon":
        yield geom["coordinates"]
    elif geom["type"] == "MultiPolygon":
        for p in geom["coordinates"]:
            yield p

def wrap_cjk(text, max_units=46.0):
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
        "slug": "south_china",
        "title": "12月华南地区晒太阳 400 IU 等时长地图",
        "adcodes": {"440000", "450000", "460000", "350000", "710000", "810000", "820000"},
        "lon_lim": (103.8, 123.5),
        "lat_lim": (17.6, 29.2),
        "cities": [
            ("广州", 113.28, 23.13, -75, 50, "right", "bottom"),
            ("深圳", 114.06, 22.54, 75, -50, "left", "top"),
            ("南宁", 108.37, 22.82, -75, 45, "right", "bottom"),
            ("桂林", 110.29, 25.27, -70, 55, "right", "bottom"),
            ("海口", 110.33, 20.03, -70, 40, "right", "bottom"),
            ("三亚", 109.51, 18.25, 70, -35, "left", "top"),
            ("福州", 119.31, 26.08, -75, 50, "right", "bottom"),
            ("厦门", 118.09, 24.48, 75, -45, "left", "top"),
            ("台北", 121.51, 25.04, 65, 50, "left", "bottom"),
        ],
        "summary": "华南全境基本位于 UVI=3 效率断崖以南，12月正午依然高效。海口、三亚仅需 12–14 分钟，广州、南宁、福州约 20–23 分钟，仅桂北山地接近 30 分钟临界线。"
    },
    {
        "slug": "east_china",
        "title": "12月华东地区晒太阳 400 IU 等时长地图",
        "adcodes": {"310000", "320000", "330000", "340000", "360000", "370000"},
        "lon_lim": (112.8, 123.6),
        "lat_lim": (23.8, 38.8),
        "cities": [
            ("上海", 121.47, 31.23, 75, 30, "left", "bottom"),
            ("南京", 118.80, 32.06, -75, 50, "right", "bottom"),
            ("杭州", 120.15, 30.27, 75, -35, "left", "top"),
            ("宁波", 121.55, 29.87, 75, -65, "left", "top"),
            ("合肥", 117.23, 31.82, -75, -35, "right", "top"),
            ("黄山", 118.17, 30.13, -75, 30, "right", "bottom"),
            ("南昌", 115.86, 28.68, -70, 45, "right", "bottom"),
            ("赣州", 114.93, 25.85, 70, -45, "left", "top"),
            ("济南", 117.00, 36.67, -75, 45, "right", "bottom"),
            ("青岛", 120.38, 36.07, 75, 35, "left", "bottom"),
        ],
        "summary": "UVI=3 效率断崖线横穿江西北部—皖南—浙北一线。赣南仍可 25 分钟左右达标；上海、南京、杭州、合肥及山东全境均跨过断崖，耗时跃升至 50–62 分钟。"
    },
    {
        "slug": "central_china",
        "title": "12月华中地区晒太阳 400 IU 等时长地图",
        "adcodes": {"410000", "420000", "430000"},
        "lon_lim": (107.8, 117.6),
        "lat_lim": (24.2, 36.8),
        "cities": [
            ("郑州", 113.67, 34.76, 75, 45, "left", "bottom"),
            ("洛阳", 112.45, 34.62, -75, 45, "right", "bottom"),
            ("武汉", 114.30, 30.58, 75, 35, "left", "bottom"),
            ("宜昌", 111.29, 30.69, -75, 45, "right", "bottom"),
            ("恩施", 109.49, 30.27, -75, -45, "right", "top"),
            ("长沙", 112.98, 28.19, 75, 35, "left", "bottom"),
            ("张家界", 110.48, 29.12, -75, 50, "right", "bottom"),
            ("郴州", 113.01, 25.77, 75, -45, "left", "top"),
        ],
        "summary": "华中恰处 UVI=3.0 效率断崖过渡带：郑州、武汉、长沙正午耗时均在 26–30 分钟紧贴断崖边缘；鄂西山地受云雾与地形影响跌入 50 分钟以上区间。"
    },
    {
        "slug": "southwest_china",
        "title": "12月西南地区晒太阳 400 IU 等时长地图",
        "adcodes": {"500000", "510000", "520000", "530000", "540000"},
        "lon_lim": (77.8, 110.6),
        "lat_lim": (20.8, 36.6),
        "cities": [
            ("拉萨", 91.13, 29.66, 0, 100, "center", "bottom"),
            ("林芝", 94.36, 29.65, 85, -50, "left", "top"),
            ("康定", 101.96, 30.05, -95, 45, "right", "bottom"),
            ("西昌", 102.26, 27.88, -90, -30, "right", "top"),
            ("攀枝花", 101.72, 26.58, -90, -65, "right", "top"),
            ("昆明", 102.71, 25.04, 85, -45, "left", "top"),
            ("丽江", 100.23, 26.86, -90, 55, "right", "bottom"),
            ("成都", 104.07, 30.66, 75, 70, "left", "bottom"),
            ("重庆", 106.50, 29.53, 85, -30, "left", "top"),
            ("贵阳", 106.63, 26.65, 85, -55, "left", "top"),
        ],
        "summary": "西南呈现全国最悬殊的地理对比：青藏高原与攀西/滇中（拉萨 7'、昆明/康定/丽江 10–11'）全国最快；仅一山之隔的成都（65'）、重庆（68'）因盆地云雾耗时翻 6 倍。"
    },
    {
        "slug": "northwest_china",
        "title": "12月西北地区晒太阳 400 IU 等时长地图",
        "adcodes": {"610000", "620000", "630000", "640000", "650000"},
        "lon_lim": (73.2, 111.6),
        "lat_lim": (31.2, 49.6),
        "cities": [
            ("西安", 108.95, 34.26, 80, 45, "left", "bottom"),
            ("延安", 109.49, 36.60, 80, 55, "left", "bottom"),
            ("兰州", 103.82, 36.06, 80, -35, "left", "top"),
            ("敦煌", 94.66, 40.14, -80, 55, "right", "bottom"),
            ("西宁", 101.78, 36.62, -85, 55, "right", "bottom"),
            ("格尔木", 94.90, 36.40, -85, -50, "right", "top"),
            ("银川", 106.23, 38.49, -80, 55, "right", "bottom"),
            ("乌鲁木齐", 87.62, 43.79, 0, 90, "center", "bottom"),
            ("吐鲁番", 89.19, 42.95, 85, -50, "left", "top"),
            ("喀什", 75.99, 39.47, 80, 50, "left", "bottom"),
        ],
        "summary": "西北干燥少云大幅补偿了高纬度劣势：青海高原（西宁 13'、格尔木 10'）与南疆（喀什 19'）效率极高；兰州（20'）、西安（26'）、乌鲁木齐（24'）正午仍在 30 分钟以内。"
    },
    {
        "slug": "north_northeast_china",
        "title": "12月华北与东北晒太阳 400 IU 等时长地图",
        "adcodes": {"110000", "120000", "130000", "140000", "150000", "210000", "220000", "230000"},
        "lon_lim": (96.8, 135.6),
        "lat_lim": (34.2, 53.8),
        "cities": [
            ("北京", 116.41, 39.90, -85, 55, "right", "bottom"),
            ("天津", 117.20, 39.08, 85, -35, "left", "top"),
            ("石家庄", 114.51, 38.04, -85, -40, "right", "top"),
            ("太原", 112.55, 37.87, -85, 45, "right", "bottom"),
            ("呼和浩特", 111.75, 40.84, -85, 70, "right", "bottom"),
            ("沈阳", 123.43, 41.80, 85, -30, "left", "top"),
            ("大连", 121.61, 38.91, 85, -60, "left", "top"),
            ("长春", 125.32, 43.82, 85, 35, "left", "bottom"),
            ("哈尔滨", 126.64, 45.76, 85, 60, "left", "bottom"),
            ("漠河", 122.54, 52.97, -85, -45, "right", "top"),
        ],
        "summary": "除内蒙古中西部高原晴朗区外，华北平原与东北全境正午 UVI 均低于 3.0（北京 57'、沈阳 59'、哈尔滨 82'），叠加冬季严寒暴露面积受限，建议每日直接口服 400 IU 补充剂。"
    },
]

levels = [0.0, 1.92, 2.40, 3.00, 4.091, 5.00, 7.20, 20.0]
colors = ["#233B61", "#3E6796", "#6B95BA", "#99C4AE", "#F3C552", "#F08919", "#D4430E"]
cmap = ListedColormap(colors)
norm = BoundaryNorm(levels, cmap.N)

for reg in REGIONS:
    BG, CARD_BG, INK, MUTED, CLIFF_RED = "#F6F3EC", "#FFFFFF", "#1B212C", "#5C6470", "#D62828"
    fig = plt.figure(figsize=(9, 12), dpi=250, facecolor=BG)

    ax_hdr = fig.add_axes([0.045, 0.855, 0.91, 0.125], facecolor=BG)
    ax_hdr.set_xlim(0, 1); ax_hdr.set_ylim(0, 1); ax_hdr.axis("off")
    ax_hdr.add_patch(patches.FancyBboxPatch(
        (0.0, 0.77), 0.62, 0.18, boxstyle="round,pad=0.01,rounding_size=0.08",
        facecolor="#EBE4D5", edgecolor="#D6CBB4", linewidth=0.8
    ))
    ax_hdr.text(0.018, 0.86, "12月冬至期区域详图 · V5.1 地形与气象连续模型", fontproperties=FP_BOLD, fontsize=8.6, color="#6A4E23", va="center")
    ax_hdr.text(1.0, 0.86, "小红书科普图卡 · 区域城市放大版", fontproperties=FP_REG, fontsize=8.4, color=MUTED, va="center", ha="right")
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

    c_lons = [reg["lon_lim"][0], reg["lon_lim"][1], reg["lon_lim"][0], reg["lon_lim"][1]]
    c_lats = [reg["lat_lim"][0], reg["lat_lim"][0], reg["lat_lim"][1], reg["lat_lim"][1]]
    cx_corners, cy_corners = albers(np.array(c_lons), np.array(c_lats))
    x_min_m, x_max_m = float(cx_corners.min()), float(cx_corners.max())
    y_min_m, y_max_m = float(cy_corners.min()), float(cy_corners.max())
    ax_map.set_xlim(x_min_m, x_max_m)
    ax_map.set_ylim(y_min_m, y_max_m)
    ax_map.set_xticks([]); ax_map.set_yticks([])

    ax_map.contourf(X_grid, Y_grid, uvi_masked, levels=levels, cmap=cmap, norm=norm, antialiased=True, zorder=3)
    sub_levels = [1.92, 2.40, 4.091, 5.00, 7.20]
    cs = ax_map.contour(X_grid, Y_grid, uvi_masked, levels=sub_levels, colors="#FFFFFF", linewidths=0.75, alpha=0.65, zorder=4)
    fmt_map = {7.20: "10'", 5.00: "14'", 4.091: "22'", 2.40: "60'", 1.92: "75'"}
    clabels = ax_map.clabel(cs, levels=sub_levels, fmt=fmt_map, inline=True, inline_spacing=3, fontsize=7.2)
    for txt in clabels:
        txt.set_fontproperties(FP_BOLD)
        txt.set_color("#222831")
        txt.set_bbox(dict(boxstyle="round,pad=0.12,rounding_size=0.2", facecolor="#FFFFFF", edgecolor="none", alpha=0.78))
        txt.set_zorder(9)

    ax_map.contour(X_grid, Y_grid, uvi_masked, levels=[3.00], colors="#FFFFFF", linewidths=3.4, alpha=0.92, zorder=5)
    ax_map.contour(X_grid, Y_grid, uvi_masked, levels=[3.00], colors=CLIFF_RED, linewidths=1.9, linestyles="--", zorder=6)

    for feat in china_full["features"]:
        adcode = str(feat["properties"].get("adcode", ""))
        if "JD" in adcode:
            continue
        is_target = adcode in reg["adcodes"]
        for poly in iter_polys(feat["geometry"]):
            ring = np.array(poly[0])
            px, py = albers(ring[:, 0], ring[:, 1])
            if not is_target:
                ax_map.fill(px, py, facecolor="#F6F3EC", edgecolor="none", alpha=0.52, zorder=6.5)
            ax_map.plot(
                px, py,
                color="#1F2937" if is_target else "#9CA3AF",
                linewidth=1.15 if is_target else 0.6,
                alpha=0.88 if is_target else 0.55,
                zorder=7.5 if is_target else 7.0
            )

    for feat in china_outline["features"]:
        for poly in iter_polys(feat["geometry"]):
            ring = np.array(poly[0])
            px, py = albers(ring[:, 0], ring[:, 1])
            ax_map.plot(px, py, color="#1F2937", linewidth=1.2, alpha=0.90, zorder=8)

    span_x = x_max_m - x_min_m
    scale = span_x / 1800.0
    res_cities = {}
    for name, clon, clat, dx_raw, dy_raw, ha, va in reg["cities"]:
        ix = np.argmin(np.abs(lons - clon))
        iy = np.argmin(np.abs(lats - clat))
        u = float(uvi_eff[iy, ix])
        k = 72.0 if u >= 5.0 else (90.0 if u >= 3.0 else 144.0)
        t_val = int(round(k / max(u, 0.1)))
        res_cities[name] = t_val
        style = "sun" if u >= 4.0 else ("mid" if u >= 3.0 else "cold")
        cx, cy = albers(clon, clat)
        dx_km, dy_km = dx_raw * scale, dy_raw * scale

        dot_fc = "#FFF7E6" if style == "sun" else ("#FFFFFF" if style == "mid" else "#E6F0FA")
        dot_ec = "#9C2B07" if style == "sun" else ("#374151" if style == "mid" else "#1D3557")
        ax_map.scatter([cx], [cy], s=36, facecolor=dot_fc, edgecolor=dot_ec, linewidth=1.3, zorder=11)
        ax_map.plot([cx, cx + dx_km * 0.72], [cy, cy + dy_km * 0.72], color="#2D333B", linewidth=0.85, alpha=0.72, zorder=10)

        t_col, b_fc, b_ec = (
            ("#7C1D05", "#FFF6E5", "#E89B48") if style == "sun"
            else (("#142B47", "#EDF4FC", "#6B90B8") if style == "cold" else ("#1F2937", "#FAF8F2", "#B8B2A6"))
        )
        ax_map.text(
            cx + dx_km, cy + dy_km, f"{name} {t_val}'",
            fontproperties=FP_BOLD, fontsize=8.4, color=t_col, ha=ha, va=va, zorder=12,
            bbox=dict(boxstyle="round,pad=0.24,rounding_size=0.25", facecolor=b_fc, edgecolor=b_ec, linewidth=0.85, alpha=0.95)
        )
    print(reg["slug"], res_cities)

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
    ax_note.text(0.032, 0.56, wrap_cjk(reg["summary"], max_units=48.0), fontproperties=FP_REG, fontsize=8.3, color="#2D3440", va="top", linespacing=1.45)

    fig.text(0.045, 0.022, "模型依据：V5.1 紫外线模型 (12月冬至期 δ=-23.3°，高原>2500m 低臭氧×1.15，K=72/90/144) · 高程：AWS Terrarium DEM", fontproperties=FP_REG, fontsize=7.0, color="#7A7F88")
    out_file = f"{BASE_DIR}/dec_vitd_{reg['slug']}_xhs.png"
    fig.savefig(out_file, dpi=250, facecolor=BG)
    plt.close(fig)
    print("Saved:", out_file)
