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

SCRATCH = "/Users/hesi/.gemini/antigravity/brain/688db8d8-96e8-42bc-9f29-6be642280b73/scratch"
OUT_PATH = "/Users/hesi/.gemini/antigravity/brain/688db8d8-96e8-42bc-9f29-6be642280b73/dec_vitd_400iu_map_xhs.png"

# --- Font Setup ---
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

# --- Albers Equal-Area Conic Projection for China ---
LAT1 = math.radians(25.0)
LAT2 = math.radians(47.0)
LAT0 = math.radians(35.0)
LON0 = math.radians(105.0)
R_KM = 6371.0

N_ALBERS = 0.5 * (math.sin(LAT1) + math.sin(LAT2))
C_ALBERS = math.cos(LAT1) ** 2 + 2.0 * N_ALBERS * math.sin(LAT1)
RHO0 = math.sqrt(C_ALBERS - 2.0 * N_ALBERS * math.sin(LAT0)) / N_ALBERS

def albers(lon_deg, lat_deg):
    lon = np.radians(lon_deg)
    lat = np.radians(lat_deg)
    theta = N_ALBERS * (lon - LON0)
    rho = np.sqrt(np.maximum(C_ALBERS - 2.0 * N_ALBERS * np.sin(lat), 1e-12)) / N_ALBERS
    x = R_KM * rho * np.sin(theta)
    y = R_KM * (RHO0 - rho * np.cos(theta))
    return x, y

# --- Load Grid Data ---
d = np.load(f"{SCRATCH}/data/china_vitd_grid.npz")
lons = d["lons"]
lats = d["lats"]
ELEV = d["elev"]
MASK = d["mask"]
S_grid = d["S"]
A_grid = d["A"]
LON, LAT = np.meshgrid(lons, lats)

def smooth2d(arr, k=1):
    if k <= 0:
        return arr
    weights = np.array([1.0, 2.0, 1.0]) / 4.0
    out = arr.copy()
    for _ in range(k):
        tmp = np.pad(out, ((0, 0), (1, 1)), mode="edge")
        out = weights[0]*tmp[:, :-2] + weights[1]*tmp[:, 1:-1] + weights[2]*tmp[:, 2:]
        tmp = np.pad(out, ((1, 1), (0, 0)), mode="edge")
        out = weights[0]*tmp[:-2, :] + weights[1]*tmp[1:-1, :] + weights[2]*tmp[2:, :]
    return out

ELEV_s = smooth2d(ELEV, k=2)

# December mid-to-late / winter solstice solar declination (lowest solar elevation of the year)
delta = -23.3
h_deg = 90.0 - np.abs(LAT - delta)
uvi_clear = 15.45 * (np.sin(np.radians(h_deg)) ** 1.058)
elev_factor = 1.0 + 0.107 * (ELEV_s / 1000.0)
plateau_factor = 1.0 + 0.15 * np.clip((ELEV_s - 2400.0) / 200.0, 0.0, 1.0)
cloud_factor = 0.85 * S_grid + 0.10
uvi_eff = uvi_clear * elev_factor * A_grid * cloud_factor * plateau_factor
uvi_eff = smooth2d(uvi_eff, k=1)

uvi_masked = np.where(MASK, uvi_eff, np.nan)
X_grid, Y_grid = albers(LON, LAT)

# --- Load Boundaries ---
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

# --- Figure Canvas (3:4 Xiaohongshu Vertical, 2250 x 3000 px) ---
BG = "#F6F3EC"
CARD_BG = "#FFFFFF"
INK = "#1B212C"
MUTED = "#5C6470"
CLIFF_RED = "#D62828"

fig = plt.figure(figsize=(9, 12), dpi=250, facecolor=BG)

# === 1. Header Zone ===
ax_hdr = fig.add_axes([0.045, 0.855, 0.91, 0.125], facecolor=BG)
ax_hdr.set_xlim(0, 1)
ax_hdr.set_ylim(0, 1)
ax_hdr.axis("off")

pill = patches.FancyBboxPatch(
    (0.0, 0.77), 0.62, 0.18,
    boxstyle="round,pad=0.01,rounding_size=0.08",
    facecolor="#EBE4D5", edgecolor="#D6CBB4", linewidth=0.8,
)
ax_hdr.add_patch(pill)
ax_hdr.text(
    0.018, 0.86, "12月冬至期紫外线模型 V5.1 · 纬度 × 实测DEM高程 × 晴天率 × 气溶胶",
    fontproperties=FP_BOLD, fontsize=8.6, color="#6A4E23", va="center"
)

ax_hdr.text(
    1.0, 0.86, "小红书科普图卡 · 全年日照最低期",
    fontproperties=FP_REG, fontsize=8.4, color=MUTED, va="center", ha="right"
)

ax_hdr.text(
    0.0, 0.48, "12月晒太阳合成 400 IU 维生素D 等时长地图",
    fontproperties=FP_BOLD, fontsize=22.5, color=INK, va="center"
)

# Unified scenario badges row
specs = [
    ("12月正午直射（全年最低）", "#FFF2DA", "#A85D00", "#E8B872"),
    ("10%体表面积（面+手背）", "#EBF4EE", "#226045", "#8AC0A4"),
    ("东亚中等肤色（III–IV型）", "#ECF1F8", "#2B4D7A", "#8FAAD0"),
    ("按地形与气象连续绘制（非省区填色）", "#FCECE9", "#9E251B", "#DF968E"),
]
x_cur = 0.0
for label, bg_c, fg_c, ed_c in specs:
    w_est = 0.0
    for ch in label:
        if ord(ch) < 128:
            w_est += 0.0085
        elif ch in "（）：–":
            w_est += 0.012
        else:
            w_est += 0.0168
    w_est += 0.023
    b = patches.FancyBboxPatch(
        (x_cur, 0.06), w_est, 0.20,
        boxstyle="round,pad=0.004,rounding_size=0.05",
        facecolor=bg_c, edgecolor=ed_c, linewidth=0.6
    )
    ax_hdr.add_patch(b)
    ax_hdr.text(
        x_cur + w_est / 2, 0.16, label,
        fontproperties=FP_BOLD, fontsize=7.8, color=fg_c,
        va="center", ha="center"
    )
    x_cur += w_est + 0.010

# === 2. Main Map Zone ===
ax_map = fig.add_axes([0.045, 0.295, 0.91, 0.545], facecolor="#EAE6DC")
for spine in ax_map.spines.values():
    spine.set_edgecolor("#D4CEC2")
    spine.set_linewidth(1.0)

x_min_m, x_max_m = -2880, 2720
y_min_m, y_max_m = -2180, 2360
ax_map.set_xlim(x_min_m, x_max_m)
ax_map.set_ylim(y_min_m, y_max_m)
ax_map.set_xticks([])
ax_map.set_yticks([])

# Subtle graticule lines
for glat in [20, 30, 40, 50]:
    glons = np.linspace(70, 138, 120)
    gx, gy = albers(glons, np.full_like(glons, glat))
    ax_map.plot(gx, gy, color="#D8D2C5", linewidth=0.5, linestyle=":", zorder=1)
    lx, ly = albers(72.0, glat)
    if y_min_m + 120 < ly < y_max_m - 120:
        ax_map.text(x_min_m + 60, ly, f"{glat}°N", fontproperties=FP_REG, fontsize=7.0, color="#8D877B", va="center", zorder=2)

for glon in [80, 90, 100, 110, 120, 130]:
    glats = np.linspace(15, 55, 120)
    gx, gy = albers(np.full_like(glats, glon), glats)
    ax_map.plot(gx, gy, color="#D8D2C5", linewidth=0.5, linestyle=":", zorder=1)

# Contour levels in UVI_eff corresponding to clean duration bands
levels = [0.0, 1.92, 2.40, 3.00, 4.091, 5.00, 7.20, 20.0]
colors = [
    "#233B61",  # >75m: midnight indigo
    "#3E6796",  # 60-75m: deep slate blue
    "#6B95BA",  # 48-60m: cool steel blue
    "#99C4AE",  # 22-30m: sage mint
    "#F3C552",  # 18-22m: warm sunlit yellow
    "#F08919",  # 10-14.4m: bright amber orange
    "#D4430E",  # <=10m: deep terracotta sun
]
cmap = ListedColormap(colors)
norm = BoundaryNorm(levels, cmap.N)

cf = ax_map.contourf(
    X_grid, Y_grid, uvi_masked,
    levels=levels, cmap=cmap, norm=norm,
    antialiased=True, zorder=3
)

# Subtle internal contour lines + manually placed clean isoline labels
sub_levels = [1.92, 2.40, 4.091, 5.00, 7.20]
cs = ax_map.contour(
    X_grid, Y_grid, uvi_masked,
    levels=sub_levels, colors="#FFFFFF", linewidths=0.6, alpha=0.6, zorder=4
)
fmt_map = {
    7.20: "10'",
    5.00: "14'",
    4.091: "22'",
    2.40: "60'",
    1.92: "75'",
}
manual_pts = [
    albers(89.5, 33.5),   # 10' inside Tibet plateau
    albers(96.0, 36.5),   # 14' in Qinghai
    albers(84.5, 37.8),   # 22' in Southern Xinjiang
    albers(115.0, 32.0),  # 60' in Anhui / Henan
    albers(121.0, 39.5),  # 75' in Liaoning / Bohai
]
clabels = ax_map.clabel(cs, levels=sub_levels, fmt=fmt_map, manual=manual_pts, inline=True, inline_spacing=3, fontsize=7.0)
for txt in clabels:
    txt.set_fontproperties(FP_BOLD)
    txt.set_color("#222831")
    txt.set_bbox(dict(boxstyle="round,pad=0.12,rounding_size=0.2", facecolor="#FFFFFF", edgecolor="none", alpha=0.78))
    txt.set_zorder(9)

# Hero UVI = 3.00 Efficiency Cliff Line (30 min -> 48 min jump)
ax_map.contour(
    X_grid, Y_grid, uvi_masked,
    levels=[3.00], colors="#FFFFFF", linewidths=3.2, alpha=0.90, zorder=5
)
ax_map.contour(
    X_grid, Y_grid, uvi_masked,
    levels=[3.00], colors=CLIFF_RED, linewidths=1.8, linestyles="--", zorder=6
)

# Subtle provincial borders (neutral reference only)
for feat in china_full["features"]:
    adcode = str(feat["properties"].get("adcode", ""))
    if "JD" in adcode:
        continue
    for poly in iter_polys(feat["geometry"]):
        ring = np.array(poly[0])
        px, py = albers(ring[:, 0], ring[:, 1])
        ax_map.plot(px, py, color="#FFFFFF", linewidth=0.5, alpha=0.45, zorder=7)

# Crisp national outline
for feat in china_outline["features"]:
    for poly in iter_polys(feat["geometry"]):
        ring = np.array(poly[0])
        px, py = albers(ring[:, 0], ring[:, 1])
        ax_map.plot(px, py, color="#2D333B", linewidth=0.95, alpha=0.88, zorder=8)

# --- City Pins & Labels ---
city_specs = [
    ("拉萨",     91.13, 29.66,   0,  115, "center", "bottom", "sun"),
    ("喀什",     75.99, 39.47,  70,   70, "left",   "bottom", "mid"),
    ("乌鲁木齐", 87.62, 43.79,   0,  100, "center", "bottom", "cold"),
    ("西宁",    101.78, 36.62,-100,   95, "right",  "bottom", "sun"),
    ("兰州",    103.82, 36.06,  95,   80, "left",   "bottom", "mid"),
    ("昆明",    102.71, 25.04, -75, -100, "right",  "top",    "sun"),
    ("康定",    101.96, 30.05,-110,  -15, "right",  "center", "sun"),
    ("成都",    104.07, 30.66,  75,   70, "left",   "bottom", "cold"),
    ("重庆",    106.50, 29.53,  95,  -20, "left",   "center", "cold"),
    ("海口",    110.33, 20.03, -20, -110, "center", "top",    "sun"),
    ("广州",    113.28, 23.13,  80,  -85, "left",   "top",    "sun"),
    ("福州",    119.31, 26.08, -75,   65, "right",  "bottom", "mid"),
    ("台北",    121.51, 25.04,  25,  115, "center", "bottom", "mid"),
    ("长沙",    112.98, 28.19,  35, -100, "left",   "top",    "cold"),
    ("西安",    108.95, 34.26,  10,   95, "center", "bottom", "cold"),
    ("武汉",    114.30, 30.58,  20,  -95, "center", "top",    "cold"),
    ("郑州",    113.67, 34.76,  80,   55, "left",   "bottom", "cold"),
    ("上海",    121.47, 31.23,  90,   10, "left",   "center", "cold"),
    ("北京",    116.41, 39.90, -90,   75, "right",  "bottom", "cold"),
    ("沈阳",    123.43, 41.80,  90,  -20, "left",   "center", "cold"),
    ("哈尔滨",  126.64, 45.76,  10,  105, "center", "bottom", "cold"),
]

city_times = {}
city_uvis = {}
for name, clon, clat, dx_km, dy_km, ha, va, style in city_specs:
    ix = np.argmin(np.abs(lons - clon))
    iy = np.argmin(np.abs(lats - clat))
    u = float(uvi_eff[iy, ix])
    k = 72.0 if u >= 5.0 else (90.0 if u >= 3.0 else 144.0)
    t_val = int(round(k / max(u, 0.1)))
    city_times[name] = t_val
    city_uvis[name] = round(u, 2)
    # Adjust badge color dynamically based on actual December UVI
    if u >= 4.0:
        style = "sun"
    elif u >= 3.0:
        style = "mid"
    else:
        style = "cold"
    cx, cy = albers(clon, clat)

    dot_fc = "#FFF7E6" if style == "sun" else ("#FFFFFF" if style == "mid" else "#E6F0FA")
    dot_ec = "#9C2B07" if style == "sun" else ("#374151" if style == "mid" else "#1D3557")
    ax_map.scatter([cx], [cy], s=26, facecolor=dot_fc, edgecolor=dot_ec, linewidth=1.2, zorder=11)

    if math.hypot(dx_km, dy_km) > 60:
        ax_map.plot([cx, cx + dx_km * 0.72], [cy, cy + dy_km * 0.72], color="#2D333B", linewidth=0.75, alpha=0.68, zorder=10)

    txt = f"{name} {t_val}'"
    if style == "sun":
        t_col, b_fc, b_ec = "#7C1D05", "#FFF6E5", "#E89B48"
    elif style == "cold":
        t_col, b_fc, b_ec = "#142B47", "#EDF4FC", "#6B90B8"
    else:
        t_col, b_fc, b_ec = "#1F2937", "#FAF8F2", "#B8B2A6"

    ax_map.text(
        cx + dx_km, cy + dy_km, txt,
        fontproperties=FP_BOLD, fontsize=7.8, color=t_col,
        ha=ha, va=va, zorder=12,
        bbox=dict(boxstyle="round,pad=0.22,rounding_size=0.25", facecolor=b_fc, edgecolor=b_ec, linewidth=0.75, alpha=0.94)
    )

print("City UVIs:", city_uvis)
print("City times:", city_times)

# Callout for UVI=3 Cliff Line (shifted south to Fujian/Taiwan Strait / Jiangxi latitude in Dec)
cx_cliff, cy_cliff = albers(118.2, 26.8)
ax_map.annotate(
    "12月 UVI=3 断崖线南移\n跨线 30'→48'（长江流域全线失守）",
    xy=(cx_cliff, cy_cliff),
    xytext=(cx_cliff + 260, cy_cliff + 270),
    fontproperties=FP_BOLD, fontsize=7.6, color="#9E1B1B",
    ha="left", va="center", zorder=13,
    bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFF1F0", edgecolor=CLIFF_RED, linewidth=1.0, alpha=0.96),
    arrowprops=dict(arrowstyle="->", color=CLIFF_RED, lw=1.3, connectionstyle="arc3,rad=-0.18")
)

# Callout for Sichuan Basin contrast
cx_sc, cy_sc = albers(105.4, 29.2)
cx_sc_txt, cy_sc_txt = albers(107.6, 24.3)
ax_map.annotate(
    "四川盆地云雾“天坑”\n晴天率仅22–25%，需晒 2 小时以上",
    xy=(cx_sc, cy_sc),
    xytext=(cx_sc_txt, cy_sc_txt),
    fontproperties=FP_BOLD, fontsize=7.5, color="#142B47",
    ha="center", va="top", zorder=13,
    bbox=dict(boxstyle="round,pad=0.28", facecolor="#EDF4FC", edgecolor="#3E6796", linewidth=0.9, alpha=0.95),
    arrowprops=dict(arrowstyle="->", color="#3E6796", lw=1.15, connectionstyle="arc3,rad=-0.15")
)

# Map Title tag inside top-left of map
ax_map.text(
    x_min_m + 95, y_max_m - 95,
    "等时长线 = 按经纬度 + 海拔DEM + 气候插值连续计算",
    fontproperties=FP_REG, fontsize=7.8, color="#4A5058", va="top", zorder=12,
    bbox=dict(boxstyle="round,pad=0.25", facecolor="#FBF9F5", edgecolor="#D8D2C5", linewidth=0.7, alpha=0.90)
)

# Mini line key inside bottom-left of map
ax_map.plot([x_min_m + 120, x_min_m + 340], [y_min_m + 215, y_min_m + 215], color=CLIFF_RED, linewidth=1.8, linestyle="--", zorder=12)
ax_map.text(x_min_m + 380, y_min_m + 215, "UVI=3 效率断崖线", fontproperties=FP_BOLD, fontsize=7.3, color="#8C1D18", va="center", zorder=12)
ax_map.plot([x_min_m + 120, x_min_m + 340], [y_min_m + 115, y_min_m + 115], color="#9CA3AF", linewidth=0.8, zorder=12)
ax_map.text(x_min_m + 380, y_min_m + 115, "省界参考（非填色边界）", fontproperties=FP_REG, fontsize=7.3, color="#5C6470", va="center", zorder=12)

# --- South China Sea Inset Box ---
ax_scs = ax_map.inset_axes([0.840, 0.022, 0.145, 0.232], facecolor="#EAE6DC")
ax_scs.set_xticks([])
ax_scs.set_yticks([])
for sp in ax_scs.spines.values():
    sp.set_edgecolor("#787165")
    sp.set_linewidth(0.9)

scs_xmin, scs_ymin = albers(106.5, 3.5)
scs_xmax, scs_ymax = albers(123.5, 24.5)
ax_scs.set_xlim(scs_xmin, scs_xmax)
ax_scs.set_ylim(scs_ymin, scs_ymax)

ax_scs.contourf(
    X_grid, Y_grid, uvi_masked,
    levels=levels, cmap=cmap, norm=norm, antialiased=True, zorder=2
)
for feat in china_outline["features"]:
    for poly in iter_polys(feat["geometry"]):
        ring = np.array(poly[0])
        px, py = albers(ring[:, 0], ring[:, 1])
        ax_scs.plot(px, py, color="#2D333B", linewidth=0.65, zorder=4)

for feat in china_full["features"]:
    if "JD" in str(feat["properties"].get("adcode", "")):
        for poly in iter_polys(feat["geometry"]):
            ring = np.array(poly[0])
            px, py = albers(ring[:, 0], ring[:, 1])
            ax_scs.fill(px, py, facecolor="#3A404A", edgecolor="#3A404A", linewidth=0.5, zorder=5)

ax_scs.text(
    0.5, 0.055, "南海诸岛", transform=ax_scs.transAxes,
    fontproperties=FP_BOLD, fontsize=7.0, color="#3A404A", ha="center", va="bottom",
    bbox=dict(boxstyle="round,pad=0.15", facecolor="#EAE6DC", edgecolor="none", alpha=0.85),
    zorder=6
)

# === 3. Segmented Legend Zone ===
ax_leg = fig.add_axes([0.045, 0.188, 0.91, 0.092], facecolor=CARD_BG)
ax_leg.set_xlim(0, 1)
ax_leg.set_ylim(0, 1)
ax_leg.set_xticks([])
ax_leg.set_yticks([])
for sp in ax_leg.spines.values():
    sp.set_edgecolor("#DFD9CC")
    sp.set_linewidth(0.9)

ax_leg.text(0.018, 0.82, "400 IU 合成耗时分级", fontproperties=FP_BOLD, fontsize=9.8, color=INK, va="center")
ax_leg.text(0.982, 0.82, "注：K值随UVI分段跳变，故 30'–48' 与 14.4'–18' 间无连续过渡", fontproperties=FP_REG, fontsize=7.6, color=MUTED, va="center", ha="right")

seg_specs = [
    ("≤10'",    "UVI≥7.2",   "#D4430E", "#FFFFFF", "极易"),
    ("10–14'",  "UVI 5–7.2", "#F08919", "#FFFFFF", "容易"),
    ("18–22'",  "UVI 4.1–5", "#F3C552", "#4E3400", "可行"),
    ("22–30'",  "UVI 3–4.1", "#99C4AE", "#173D2B", "需坚持"),
    ("48–60'",  "UVI 2.4–3", "#6B95BA", "#FFFFFF", "困难"),
    ("60–75'",  "UVI 1.9–2.4","#3E6796", "#FFFFFF", "极难"),
    (">75'",    "UVI<1.9",   "#233B61", "#FFFFFF", "晒不出"),
]

x0 = 0.018
bw = 0.123
gap = 0.006
cliff_gap = 0.042
for idx, (dur_lbl, uvi_lbl, bg_c, fg_c, tag_lbl) in enumerate(seg_specs):
    if idx == 4:
        cx_div = x0 + cliff_gap * 0.42
        ax_leg.plot([cx_div, cx_div], [0.16, 0.68], color=CLIFF_RED, linewidth=1.8, linestyle="--")
        ax_leg.text(cx_div, 0.06, "断崖", fontproperties=FP_BOLD, fontsize=7.2, color=CLIFF_RED, ha="center", va="center")
        x0 += cliff_gap
    rect = patches.FancyBboxPatch(
        (x0, 0.34), bw, 0.31,
        boxstyle="round,pad=0.002,rounding_size=0.025",
        facecolor=bg_c, edgecolor="none"
    )
    ax_leg.add_patch(rect)
    ax_leg.text(x0 + bw/2, 0.495, f"{dur_lbl} · {tag_lbl}", fontproperties=FP_BOLD, fontsize=8.3, color=fg_c, ha="center", va="center")
    ax_leg.text(x0 + bw/2, 0.18, uvi_lbl, fontproperties=FP_REG, fontsize=7.3, color=MUTED, ha="center", va="center")
    x0 += bw + gap

# === 4. Bottom 3 Insight Cards + Footer ===
def wrap_cjk(text, max_units=16.5):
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
    lines = []
    cur = ""
    cur_w = 0.0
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

cards = [
    (
        "01 高原与华南硬核兜底",
        "#FFF6E8", "#E39B3B", "#7A4200",
        f"冬至期太阳高度降至全年最低，但西藏({city_times['拉萨']}')、川西({city_times['康定']}')、昆明({city_times['昆明']}')及海口({city_times['海口']}')/广州({city_times['广州']}')仍能高效合成。"
    ),
    (
        "02 长江流域跨过断崖",
        "#EFF6F2", "#5D9B7E", "#1F543D",
        f"相比11月，UVI=3 断崖线进一步南压至北纬26–28°。武汉({city_times['武汉']}')、长沙({city_times['长沙']}')、上海({city_times['上海']}')均跌入低效区。"
    ),
    (
        "03 淮河以北建议直接补剂",
        "#EEF3FA", "#4A73A8", "#1B3B66",
        f"华北、东北及西北盆地正午 UVI<2（北京{city_times['北京']}'、哈尔滨{city_times['哈尔滨']}'），穿衣面积有限极难晒够，建议每日口服 400 IU。"
    ),
]

cw = 0.292
c_gap = 0.017
for i, (ctitle, cbg, cec, ctc, cbody) in enumerate(cards):
    cx0 = 0.045 + i * (cw + c_gap)
    ax_c = fig.add_axes([cx0, 0.048, cw, 0.125], facecolor=cbg)
    ax_c.set_xlim(0, 1)
    ax_c.set_ylim(0, 1)
    ax_c.set_xticks([])
    ax_c.set_yticks([])
    for sp in ax_c.spines.values():
        sp.set_edgecolor(cec)
        sp.set_linewidth(1.0)
    ax_c.add_patch(patches.Rectangle((0, 0.92), 1, 0.08, facecolor=cec, edgecolor="none"))
    ax_c.text(0.06, 0.75, ctitle, fontproperties=FP_BOLD, fontsize=9.5, color=ctc, va="center")
    ax_c.text(
        0.06, 0.56, wrap_cjk(cbody, max_units=16.8),
        fontproperties=FP_REG, fontsize=7.8, color="#2D3440",
        va="top", linespacing=1.42
    )

fig.text(
    0.045, 0.022,
    "模型依据：V5.1 紫外线模型 (12月冬至期太阳赤纬 δ=-23.3°，高原>2500m 低臭氧×1.15，K=72/90/144) · 高程：AWS Terrarium DEM · 审图参考 DataV GeoAtlas",
    fontproperties=FP_REG, fontsize=7.0, color="#7A7F88"
)

fig.savefig(OUT_PATH, dpi=250, facecolor=BG)
plt.close(fig)
print("Saved:", OUT_PATH)
