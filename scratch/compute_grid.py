import json
import math
import numpy as np
from PIL import Image
from matplotlib.path import Path

SCRATCH = "/Users/hesi/.gemini/antigravity/brain/688db8d8-96e8-42bc-9f29-6be642280b73/scratch"
TILE_DIR = f"{SCRATCH}/data/dem_tiles"

# 1. Load Terrarium DEM tiles (z=5, x=22..28, y=10..14)
z = 5
x_min, x_max = 22, 28
y_min, y_max = 10, 14
nx_tiles = x_max - x_min + 1
ny_tiles = y_max - y_min + 1

mosaic = np.zeros((ny_tiles * 256, nx_tiles * 256), dtype=np.float32)
for ty in range(y_min, y_max + 1):
    for tx in range(x_min, x_max + 1):
        img = np.array(Image.open(f"{TILE_DIR}/5_{tx}_{ty}.png").convert("RGB"), dtype=np.float32)
        elev = (img[:, :, 0] * 256.0 + img[:, :, 1] + img[:, :, 2] / 256.0) - 32768.0
        r0 = (ty - y_min) * 256
        c0 = (tx - x_min) * 256
        mosaic[r0:r0+256, c0:c0+256] = elev

# Build regular lon/lat grid at 0.08 deg resolution
lons = np.arange(73.0, 135.6 + 0.04, 0.08)
lats = np.arange(17.5, 53.8 + 0.04, 0.08)
LON, LAT = np.meshgrid(lons, lats)

# Sample elevation from Web Mercator mosaic using bilinear interpolation
n = 2 ** z
xf = (LON + 180.0) / 360.0 * n - x_min
lat_rad = np.radians(LAT)
yf = (1.0 - np.arcsinh(np.tan(lat_rad)) / math.pi) / 2.0 * n - y_min

px = np.clip(xf * 256.0, 0, mosaic.shape[1] - 1.001)
py = np.clip(yf * 256.0, 0, mosaic.shape[0] - 1.001)
x0 = np.floor(px).astype(int)
y0 = np.floor(py).astype(int)
dx = px - x0
dy = py - y0

ELEV = (
    mosaic[y0, x0] * (1 - dx) * (1 - dy)
    + mosaic[y0, x0 + 1] * dx * (1 - dy)
    + mosaic[y0 + 1, x0] * (1 - dx) * dy
    + mosaic[y0 + 1, x0 + 1] * dx * dy
)
ELEV = np.maximum(ELEV, 0.0)

# 2. Mask China landmass (mainland + Hainan + Taiwan + HK/Macau) using china_full.json
with open(f"{SCRATCH}/data/china_full.json") as f:
    china_geo = json.load(f)

pts = np.column_stack([LON.ravel(), LAT.ravel()])
mask = np.zeros(len(pts), dtype=bool)

for feat in china_geo["features"]:
    adcode = str(feat["properties"].get("adcode", ""))
    if "JD" in adcode:
        continue
    geom = feat["geometry"]
    polys = []
    if geom["type"] == "Polygon":
        polys = [geom["coordinates"]]
    elif geom["type"] == "MultiPolygon":
        polys = geom["coordinates"]
    for poly in polys:
        outer = np.array(poly[0])
        # Bounding box prefilter for speed
        minx, miny = outer[:, 0].min(), outer[:, 1].min()
        maxx, maxy = outer[:, 0].max(), outer[:, 1].max()
        cand = (pts[:, 0] >= minx) & (pts[:, 0] <= maxx) & (pts[:, 1] >= miny) & (pts[:, 1] <= maxy)
        if not np.any(cand):
            continue
        in_outer = Path(outer).contains_points(pts[cand])
        # Subtract holes if any
        for hole in poly[1:]:
            in_hole = Path(np.array(hole)).contains_points(pts[cand])
            in_outer &= ~in_hole
        idx = np.where(cand)[0]
        mask[idx[in_outer]] = True

MASK = mask.reshape(LON.shape)
print(f"Grid shape: {LON.shape}, China land pixels: {MASK.sum()}")

# 3. Document V5.1 reference anchors: (name, lon, lat, elev_m, S, A)
# Placed at climatic/population centers matching the document's 33 rows (+ HK/Macau)
anchors = [
    ("西藏",   91.1, 29.7, 3500, 0.65, 1.00),
    ("云南",  102.7, 25.0, 1900, 0.60, 0.88),
    ("青海",  100.5, 35.8, 2200, 0.65, 0.90),
    ("海南",  109.9, 19.3,   50, 0.50, 0.90),
    ("台湾",  121.0, 23.7,  100, 0.55, 0.88),
    ("新疆南", 79.0, 39.0, 1000, 0.75, 0.85),
    ("广西",  108.3, 23.5,  150, 0.45, 0.88),
    ("福建",  118.5, 26.0,  100, 0.50, 0.85),
    ("广东",  113.3, 23.1,  100, 0.45, 0.87),
    ("香港",  114.2, 22.3,   50, 0.45, 0.87),
    ("宁夏",  106.2, 37.5, 1200, 0.55, 0.88),
    ("甘肃",  102.5, 38.0, 1500, 0.60, 0.82),
    ("新疆",   86.5, 43.0,  800, 0.70, 0.85),
    ("山西",  112.5, 37.5,  800, 0.55, 0.82),
    ("陕西",  108.9, 34.3,  800, 0.50, 0.80),
    ("江西",  115.9, 28.0,  100, 0.45, 0.80),
    ("内蒙古",111.7, 41.5, 1000, 0.60, 0.85),
    ("湖南",  112.5, 28.0,  200, 0.42, 0.80),
    ("贵州",  106.7, 26.6, 1000, 0.35, 0.80),
    ("浙江",  120.2, 30.0,   50, 0.45, 0.75),
    ("河南",  113.7, 34.3,  300, 0.45, 0.78),
    ("山东",  118.0, 36.5,   50, 0.50, 0.78),
    ("湖北",  113.5, 30.8,  100, 0.40, 0.78),
    ("安徽",  117.3, 32.0,  100, 0.42, 0.75),
    ("河北",  115.0, 38.8,   50, 0.48, 0.78),
    ("上海",  121.5, 31.2,   50, 0.40, 0.72),
    ("江苏",  119.5, 33.0,   50, 0.42, 0.72),
    ("天津",  117.2, 39.1,   50, 0.45, 0.78),
    ("北京",  116.4, 39.9,   50, 0.45, 0.78),
    ("辽宁",  123.4, 41.5,   50, 0.48, 0.78),
    ("吉林",  125.5, 43.8,  200, 0.45, 0.75),
    ("四川",  104.1, 30.6,  500, 0.25, 0.75),
    ("重庆",  106.5, 29.5,  400, 0.22, 0.75),
    ("黑龙江",127.0, 46.2,  200, 0.42, 0.72),
]

a_lon = np.array([a[1] for a in anchors])
a_lat = np.array([a[2] for a in anchors])
a_elev = np.array([a[3] for a in anchors], dtype=float)
a_S = np.array([a[4] for a in anchors])
a_A = np.array([a[5] for a in anchors])

# Smooth IDW/Gaussian-like interpolation in (lon, lat, elev) space
# Scaling: 1 km elevation difference ~ 2.5 deg horizontal separation
# This keeps Sichuan Basin foggy while Western Sichuan plateau adopts plateau sunshine/clean air.
S_grid = np.zeros_like(LON)
A_grid = np.zeros_like(LON)

w_sum = np.zeros_like(LON)
for i in range(len(anchors)):
    d2 = (LON - a_lon[i])**2 + (LAT - a_lat[i])**2 + ((ELEV - a_elev[i]) / 1000.0 * 2.5)**2
    # Gaussian + soft inverse-distance blend (sigma ~ 4.2 deg)
    w = 1.0 / (d2 + 1.5**2)**1.8
    S_grid += w * a_S[i]
    A_grid += w * a_A[i]
    w_sum += w

S_grid /= w_sum
A_grid /= w_sum

# 4. Compute V5.1 Effective Noon UVI and 400 IU Duration
delta = -21.5
h_deg = 90.0 - np.abs(LAT - delta)
h_rad = np.radians(h_deg)
uvi_clear = 15.45 * (np.sin(h_rad) ** 1.058)
elev_factor = 1.0 + 0.107 * (ELEV / 1000.0)
# Plateau > 2500m extra x1.15 (smooth transition over 200m around 2500m to avoid noisy coastline/jagged contour artifacts, or sharp >2500)
# Wait: let's test sharp vs slightly smoothed 100m transition
plateau_factor = np.where(ELEV > 2500.0, 1.15, 1.0)
cloud_factor = 0.85 * S_grid + 0.10

uvi_eff = uvi_clear * elev_factor * A_grid * cloud_factor * plateau_factor

K = np.where(uvi_eff >= 5.0, 72.0, np.where(uvi_eff >= 3.0, 90.0, 144.0))
t_400 = K / np.maximum(uvi_eff, 0.1)

np.savez(
    f"{SCRATCH}/data/china_vitd_grid.npz",
    lons=lons, lats=lats, elev=ELEV, mask=MASK,
    S=S_grid, A=A_grid, uvi_clear=uvi_clear, uvi_eff=uvi_eff, t_400=t_400
)

# Print sample cities
cities = [
    ("拉萨", 91.13, 29.66),
    ("丽江", 100.23, 26.87),
    ("昆明", 102.71, 25.04),
    ("西宁", 101.78, 36.62),
    ("海口", 110.33, 20.03),
    ("三亚", 109.51, 18.25),
    ("台北", 121.51, 25.04),
    ("喀什", 75.99, 39.47),
    ("乌鲁木齐", 87.62, 43.79),
    ("广州", 113.28, 23.13),
    ("南宁", 108.32, 22.82),
    ("福州", 119.31, 26.08),
    ("兰州", 103.82, 36.06),
    ("西安", 108.95, 34.26),
    ("成都", 104.07, 30.66),
    ("康定(川西)", 101.96, 30.05),
    ("重庆", 106.50, 29.53),
    ("长沙", 112.98, 28.19),
    ("武汉", 114.30, 30.58),
    ("杭州", 120.15, 30.29),
    ("上海", 121.47, 31.23),
    ("南京", 118.77, 32.04),
    ("郑州", 113.67, 34.76),
    ("济南", 117.00, 36.68),
    ("北京", 116.41, 39.90),
    ("沈阳", 123.43, 41.80),
    ("长春", 125.32, 43.89),
    ("哈尔滨", 126.64, 45.76),
]
print(f"{'城市':<10} {'Elev(m)':>7} {'S':>5} {'A':>5} {'UVI':>5} {'t400(m)':>7}")
for name, clon, clat in cities:
    ix = np.argmin(np.abs(lons - clon))
    iy = np.argmin(np.abs(lats - clat))
    print(f"{name:<10} {ELEV[iy, ix]:7.0f} {S_grid[iy, ix]:5.2f} {A_grid[iy, ix]:5.2f} {uvi_eff[iy, ix]:5.2f} {t_400[iy, ix]:7.1f}")
