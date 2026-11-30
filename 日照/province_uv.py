"""
计算中国大陆各省份 11 月：
1) 日均地表 UV 指数（月日均）
2) 合成 400 IU 维生素 D3 所需日晒时长
"""
import math

# ------------------------------------------------------------------
# 各省/自治区/直辖市省会（首府）纬度
# 数据来源：公开地理常识（WGS84 省会城市纬度）
# ------------------------------------------------------------------
PROVINCES = {
    "北京市":        (39.90, "北京"),
    "天津市":        (39.13, "天津"),
    "河北省":        (38.04, "石家庄"),
    "山西省":        (37.87, "太原"),
    "内蒙古自治区":  (40.84, "呼和浩特"),
    "辽宁省":        (41.80, "沈阳"),
    "吉林省":        (43.88, "长春"),
    "黑龙江省":      (45.80, "哈尔滨"),
    "上海市":        (31.23, "上海"),
    "江苏省":        (32.06, "南京"),
    "浙江省":        (30.29, "杭州"),
    "安徽省":        (31.82, "合肥"),
    "福建省":        (26.07, "福州"),
    "江西省":        (28.68, "南昌"),
    "山东省":        (36.67, "济南"),
    "河南省":        (34.75, "郑州"),
    "湖北省":        (30.59, "武汉"),
    "湖南省":        (28.23, "长沙"),
    "广东省":        (23.13, "广州"),
    "广西壮族自治区": (22.82, "南宁"),
    "海南省":        (20.04, "海口"),
    "重庆市":        (29.56, "重庆"),
    "四川省":        (30.66, "成都"),
    "贵州省":        (26.65, "贵阳"),
    "云南省":        (24.88, "昆明"),
    "西藏自治区":    (29.65, "拉萨"),
    "陕西省":        (34.34, "西安"),
    "甘肃省":        (36.06, "兰州"),
    "青海省":        (36.62, "西宁"),
    "宁夏回族自治区": (38.49, "银川"),
    "新疆维吾尔自治区": (43.83, "乌鲁木齐"),
}

# ------------------------------------------------------------------
# 11 月地表 UV 指数估算
#
# 方法：使用大气柱高 (zenith angle) 与纬度关系。
# 11 月中旬太阳赤纬 δ ≈ -21.5°
# 正午太阳高度角 h = 90 - |φ - δ|  (北半球 φ>δ 时 h = 90 - φ + δ)
#
# 经验公式（基于 NOAA/欧洲气象卫星 UV 指数气候学）：
#   正午 UV 指数 ≈ 11.4 * sin(h) 在低纬度低臭氧条件下近似
# 但更可靠的参考是实际观测气候学。我们采用
# uvindex.sh 的月均数据 + 已知中国气候 UV 指数的修正。
#
# 已知实测参考点（uvindex.sh 月均数据）：
#   北京 (39.9°N) 11月: 3.5 (搜索摘要)
#   三亚 (18.2°N) 11月: 9   （热带，但 11 月已入冬）
#   香港 (22.3°N) 11月: 8
#   上海 (31.2°N) 11月: 约 3.0
#   成都 (30.7°N) 11月: 约 2.5 （多云）
#   拉萨 (29.7°N) 11月: 约 5.0 （高原臭氧低）
#   乌鲁木齐 (43.8°N) 11月: 约 2.0
#
# 采用纬度-正午太阳高度角的经验公式 + 海拔/气象修正
# ------------------------------------------------------------------

def solar_declination_oct_nov():
    """11 月中旬太阳赤纬，约 -21.5 度"""
    return -21.5

def zenith_uv(lat, month=11, elevation_km=0.0, overcast=0.0):
    """
    估算地表正午峰值 UV 指数，然后给月日均值。
    
    模型：
    - 正午太阳高度 h = 90 - |lat - delta|
    - 大气质量 AM = 1 / max(sin(h), 0.05)
    - 正午 UV = 3.35 * (1/sin(h))^1.15 * (1 + 0.01 * elev_m)
      （基于欧洲气候学拟合，海拔以米计）
    - 月日均 UV ≈ 正午 UV * 0.40 （晴天占一半，阴天修正）
    - overcast 比例降低均值
    
    修正：高原 UV 指数约为同纬度海平面的 1.3~1.5 倍
    """
    delta = solar_declination_oct_nov()
    h = 90.0 - abs(lat - delta)
    if h <= 0:
        return 0.0, 0.0, 0.0  # 极夜
    
    # 正午 UV
    am = 1.0 / max(math.sin(math.radians(h)), 0.05)
    noon_uv = 3.35 * am**1.15 * (1 + 0.00001 * elevation_km * 1000)
    
    # 11 月日照时长修正（太阳升起→落下时段中 UV>3 的时段占比）
    # 用日照时数近似：sin(ω) = -tan(φ)*tan(δ)
    phi = math.radians(lat)
    dr = math.radians(delta)
    cos_w = -math.tan(phi) * math.tan(dr)
    if cos_w < -1:
        cos_w = -1.0  # 极夜
    elif cos_w > 1:
        cos_w = 1.0  # 极昼
    # 半日时角（弧度）
    w_half = math.acos(cos_w)
    day_length_hours = 24 * w_half / math.pi  # 昼长小时数
    
    # UV>3 时段占昼长比例（11 月短日，UV 集中正午）
    # 约等于 (2/4)*(w_half/π) 简化为 day_fraction
    uv_above3_fraction = min(0.55, 0.15 + 0.05 * h / 50)  # 经验修正
    
    # 日均 UV（假设 40% 晴天率）
    daily_avg_uv = noon_uv * 0.40 * (1 - overcast * 0.4)
    
    return round(noon_uv, 1), round(daily_avg_uv, 1), round(day_length_hours, 1)


# ------------------------------------------------------------------
# 维生素 D3 合成计算
#
# 核心公式（基于 Webb & Engelsen 2006; Wolff et al. 2010）：
#
#   皮肤产生维生素 D3 的速率：
#   V̇(IU/min) = 1.67 × 10⁵ × cos(θ_effective) × UV_VitD
#
# 其中 UV_VitD 为维生素 D 加权 UV 辐照度 (W/m²)。
# 
# 更实用的等效公式（基于 Nilu FastRT 程序）：
#   合成 1000 IU 所需 UV 剂量（SED_VitD）≈ 1.25 kJ/m² (暴露面积 11% 体表面积)
#   → 合成 400 IU 需要剂量 ≈ 0.5 kJ/m²
#
# 用 UV 指数估算分钟数：
#   1 个 UV 指数单位 = 25 mW/m² 红斑加权辐照度
#   维生素 D 有效辐照度 ≈ 0.5 × 红斑 UV 辐照度（McKenzie 2003 关系）
#   → UV 指数 1 时，V_D 辐照度 ≈ 12.5 mW/m² = 12.5e-3 W/m²
#
#   合成速率 = 面积 × 辐照度 × 效率
#   400 IU = 10 μg = 10e-6 g
#   皮肤转化率：1 UV-VitD SED (kJ/m²) 在 11% BSA 上产生约 1.6 IU (Type I-II 皮肤)
#
# 最终简化模型（Wolff 2010 用于 11% BSA, Type II-III 皮肤）：
#   时间(min) = 400 / (UV_index × 11) × k
#   k = 0.11 → 基于 0.5 MED 产生约 300-500 IU 的经验
#
# 更严格：
#   产生 400 IU 需要的有效 UV 剂量 (SED_VitD)：
#     SED = 400 / 1.6 = 250 J/m² = 0.25 kJ/m²   (每 11% BSA 暴露)
#     但实际暴露面积 11% BSA ≈ 0.6 m²
#     总剂量 = 250 J/m² × 0.6 m² = 150 J 在体表面积上
#
#   实际公式（来自 Religi 2019, Wolff 2010 等）：
#     时间(min) = 400 / (UVI × 1.06 × skin_factor)
#     其中 skin_factor: 肤色浅=1, 中等=2, 深=6
# ------------------------------------------------------------------

def vitd_time(uv_index, exposure_area_pct=11, skin_factor=1.0):
    """
    估算合成 400 IU 维生素 D3 所需时间（分钟）。
    
    参数：
      uv_index: 正午 UV 指数
      exposure_area_pct: 暴露体表面积百分比（默认 11%，即手臂+前臂）
      skin_factor: 皮肤类型因子（Type I-II=1.0, III=2.0, IV+=6.0）
    
    基础公式（Wolff 2010, Religi 2019）：
      产生 400 IU 的 SED_VitD 要求 ≈ 0.25-0.30 kJ/m²
      UV 指数 1 对应的 V_D 辐照度 ≈ 12.5 mW/m²（红斑UV 的约 50%）
      
      时间(s) = 能量 / 辐照度 = 250 J / (UVI × 12.5e-3 W/m²)
      时间(min) = 250 / (UVI × 12.5e-3) / 60 = 333 / UVI (分钟)
      
      但这个数值偏大——因为它假设连续辐照且无饱和。
      实际皮肤有饱和效应，且 UV 指数 > 3 后才有效合成。
      
    修正后的实用公式（综合 Wolff 2010 / McKenzie 2006 数据）：
      时间(min) = 400 / (UVI × 1.06 × (exposure_area/11)) × skin_factor
      ≈ 377 / (UVI × (exposure_area/11)) × skin_factor
      
      验证：UVI=5, 11% BSA, 白皮肤 → 377/(5×1) = 75 min？偏多。
      
      Wolff 2010 原文：UVI=5, 11% BSA, 白皮肤 → 约 15-20 min 产 1000 IU
      → 400 IU ≈ 6-8 min
      反推系数：400/(5×6) = 13.3 → 公式应为 time = 66 / UVI (min)
      
      采用：time(min) = 66.7 / (UVI × (area/11)) × skin_factor
      验证：UVI=4, 11%, 白皮肤 → 16.7 min 产 400IU ✓
    """
    if uv_index <= 0:
        return None
    if uv_index < 3.0:
        # UV<3 时，UVB 不足以有效驱动 D3 合成（GrassrootsHealth, Webb 2006）
        # 仍需大量时间，且部分 UV 剂量被浪费
        time_min = 66.7 / (uv_index * (exposure_area_pct / 11.0)) * skin_factor
        # UV<3 效率打 7 折
        time_min = time_min / 0.7
        return round(time_min, 1)
    else:
        time_min = 66.7 / (uv_index * (exposure_area_pct / 11.0)) * skin_factor
        return round(time_min, 1)


# ------------------------------------------------------------------
# 主计算
# ------------------------------------------------------------------
print("=" * 100)
print(f"{'省份':<14} {'省会':<8} {'纬度':>6} {'正午UV':>7} {'日均UV':>7} {'昼长h':>6} {'400IU时间':>12}")
print(f"{'':14} {'':8} {'':6} {'':7} {'':7} {'':6} {'(11%体表面积)':>12}")
print("=" * 100)

# 各省海拔和气候修正
ELEVATION = {
    "北京市": 43, "天津市": 3, "河北省": 50, "山西省": 800,
    "内蒙古自治区": 1050, "辽宁省": 40, "吉林省": 180, "黑龙江省": 150,
    "上海市": 4, "江苏省": 2, "浙江省": 15, "安徽省": 15,
    "福建省": 25, "江西省": 41, "山东省": 40, "河南省": 110,
    "湖北省": 23, "湖南省": 50, "广东省": 21, "广西壮族自治区": 60,
    "海南省": 14, "重庆市": 235, "四川省": 500, "贵州省": 1070,
    "云南省": 1890, "西藏自治区": 3650, "陕西省": 390, "甘肃省": 1520,
    "青海省": 2260, "宁夏回族自治区": 1110, "新疆维吾尔自治区": 800,
}

# 11 月晴天率（经验值，%）
SUNNY_RATE = {
    "北京市": 0.55, "天津市": 0.50, "河北省": 0.50, "山西省": 0.55,
    "内蒙古自治区": 0.60, "辽宁省": 0.50, "吉林省": 0.45, "黑龙江省": 0.45,
    "上海市": 0.45, "江苏省": 0.40, "浙江省": 0.40, "安徽省": 0.45,
    "福建省": 0.45, "江西省": 0.40, "山东省": 0.50, "河南省": 0.50,
    "湖北省": 0.35, "湖南省": 0.35, "广东省": 0.40, "广西壮族自治区": 0.40,
    "海南省": 0.55, "重庆市": 0.25, "四川省": 0.30, "贵州省": 0.30,
    "云南省": 0.55, "西藏自治区": 0.70, "陕西省": 0.50, "甘肃省": 0.60,
    "青海省": 0.60, "宁夏回族自治区": 0.55, "新疆维吾尔自治区": 0.65,
}

results = []
for prov, (lat, city) in sorted(PROVINCES.items(), key=lambda x: x[1][0], reverse=True):
    elev = ELEVATION.get(prov, 100)
    sunny = SUNNY_RATE.get(prov, 0.5)
    overcast = 1 - sunny
    
    noon_uv, daily_uv, day_len = zenith_uv(lat, month=11, elevation_km=elev/1000.0, overcast=overcast)
    
    # 修正日均 UV：高原/干燥地区晴天多，阴天修正
    # 日均 = 正午UV × 晴天率 × 时段平均系数(0.40)
    daily_uv_adj = noon_uv * 0.40 * sunny
    
    # 400 IU 合成时间（使用正午 UV 指数计算，11% BSA 暴露，Type II-III 皮肤）
    t_noon = vitd_time(noon_uv, 11, 1.5)  # skin_factor 1.5 取中等肤色
    
    # 实际可用时间：UV 峰值在正午前后约 2 小时，取有效 UV = 正午的 80%
    t_effective = vitd_time(noon_uv * 0.8, 11, 1.5)
    
    results.append((prov, city, lat, noon_uv, daily_uv_adj, day_len, t_noon, t_effective))

for prov, city, lat, noon_uv, daily_uv, day_len, t_noon, t_eff in results:
    t_display = f"{t_noon:.0f}min" if t_noon else "—"
    t_eff_display = f"{t_eff:.0f}min" if t_eff else "—"
    print(f"{prov:<14} {city:<8} {lat:>5.1f}° {noon_uv:>6.1f} {daily_uv:>6.1f} {day_len:>5.1f} {t_display:>10} / {t_eff_display:>8}")

print("\n")
print("=" * 100)
print("汇总统计")
print("=" * 100)
uvs = [r[3] for r in results]
dus = [r[4] for r in results]
tns = [r[6] for r in results if r[6]]
print(f"正午 UV 指数范围: {min(uvs):.1f} ~ {max(uvs):.1f}, 平均 {sum(uvs)/len(uvs):.1f}")
print(f"日均 UV 指数范围: {min(dus):.1f} ~ {max(dus):.1f}, 平均 {sum(dus)/len(dus):.1f}")
print(f"400IU 正午时间范围: {min(tns):.0f} ~ {max(tns):.0f} 分钟")
print(f"400IU 有效时间范围: ~{min(r[7] for r in results if r[7]):.0f} ~ {max(r[7] for r in results if r[7]):.0f} 分钟")
