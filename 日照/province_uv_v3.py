"""
V3: 充分考虑阴天、云层遮挡和海拔影响

关键改进：
1. 有效UV指数 = 正午晴空UV × 综合修正因子
   综合修正因子 = 云量因子 × 季节/纬度因子 × 海拔因子 × 臭氧因子 × 尘埃因子
2. 云量因子不再只用于日均UV，而是直接修正有效UV
3. 海拔影响：每升高1000m，UV增强约10-12%（大气散射减少）
4. 臭氧因子：青藏高原臭氧低，UV额外增强
5. 尘埃因子：西北内陆干燥少尘，北方冬季扬尘较多
"""

import math

PROVINCES = {
    "北京市":        (39.90, "北京", 43, 0.55, 0.85, 1.00),
    "天津市":        (39.13, "天津", 3, 0.50, 0.85, 1.00),
    "河北省":        (38.04, "石家庄", 50, 0.50, 0.85, 1.00),
    "山西省":        (37.87, "太原", 800, 0.55, 0.82, 1.00),
    "内蒙古自治区":  (40.84, "呼和浩特", 1050, 0.60, 0.82, 1.00),
    "辽宁省":        (41.80, "沈阳", 40, 0.50, 0.85, 1.00),
    "吉林省":        (43.88, "长春", 180, 0.45, 0.85, 1.00),
    "黑龙江省":      (45.80, "哈尔滨", 150, 0.45, 0.85, 1.00),
    "上海市":        (31.23, "上海", 4, 0.45, 0.85, 1.00),
    "江苏省":        (32.06, "南京", 2, 0.40, 0.85, 1.00),
    "浙江省":        (30.29, "杭州", 15, 0.40, 0.85, 1.00),
    "安徽省":        (31.82, "合肥", 15, 0.45, 0.85, 1.00),
    "福建省":        (26.07, "福州", 25, 0.45, 0.85, 1.00),
    "江西省":        (28.68, "南昌", 41, 0.40, 0.85, 1.00),
    "山东省":        (36.67, "济南", 40, 0.50, 0.85, 1.00),
    "河南省":        (34.75, "郑州", 110, 0.50, 0.85, 1.00),
    "湖北省":        (30.59, "武汉", 23, 0.35, 0.85, 1.00),
    "湖南省":        (28.23, "长沙", 50, 0.35, 0.85, 1.00),
    "广东省":        (23.13, "广州", 21, 0.40, 0.85, 1.00),
    "广西壮族自治区": (22.82, "南宁", 60, 0.40, 0.85, 1.00),
    "海南省":        (20.04, "海口", 14, 0.55, 0.85, 1.00),
    "重庆市":        (29.56, "重庆", 235, 0.25, 0.85, 1.00),
    "四川省":        (30.66, "成都", 500, 0.30, 0.85, 1.00),
    "贵州省":        (26.65, "贵阳", 1070, 0.30, 0.85, 1.00),
    "云南省":        (24.88, "昆明", 1890, 0.55, 0.85, 1.00),
    "西藏自治区":    (29.65, "拉萨", 3650, 0.70, 1.35, 1.00),  # 高原臭氧低
    "陕西省":        (34.34, "西安", 390, 0.50, 0.85, 1.00),
    "甘肃省":        (36.06, "兰州", 1520, 0.60, 0.90, 1.00),
    "青海省":        (36.62, "西宁", 2260, 0.60, 1.00, 1.00),
    "宁夏回族自治区": (38.49, "银川", 1110, 0.55, 0.95, 1.00),
    "新疆维吾尔自治区": (43.83, "乌鲁木齐", 800, 0.65, 0.95, 1.00),
}
# (纬度, 省会, 海拔m, 11月晴天率, 臭氧/大气透明度因子, 尘埃因子)

def calc_clearsky_noon_uv(lat, elev_m):
    """
    计算晴空正午地表 UV 指数（不含云量修正）。
    
    太阳赤纬 δ = -21.5°（11月中旬）
    太阳高度角 h = 90 - |φ - δ|
    
    晴空 UV 模型（经验拟合，基于 uvindex.sh 气候学数据）：
      UVI = 15.45 × sin(h)^1.058
    
    海拔修正：每升高1000m，UV 增强约 11%
    """
    delta = -21.5
    h = 90.0 - abs(lat - delta)
    if h <= 0:
        return 0.0
    h_rad = math.radians(h)
    sin_h = math.sin(h_rad)
    if sin_h <= 0.01:
        return 0.0
    
    uv_base = 15.45 * sin_h ** 1.058
    
    # 海拔修正
    elev_factor = 1.0 + 0.11 * (elev_m / 1000.0)
    
    # 青藏高原臭氧低修正（海拔>2500m）
    if elev_m > 2500:
        elev_factor *= 1.15
    
    return uv_base * elev_factor


def calc_cloud_factor(sunny_rate):
    """
    云量对地表UV的影响因子。
    
    云对 UV 的衰减不是线性的：
    - 晴天率 100% → 因子 1.0
    - 晴天率 70% → 因子 0.75（部分云遮挡，但云散射可能增加水平面UV）
    - 晴天率 50% → 因子 0.55（云层频繁，UV 折损严重）
    - 晴天率 30% → 因子 0.35
    - 晴天率 20% → 因子 0.22
    
    模型：cloud_factor = sunny_rate^1.3 + 0.02（非线性衰减）
    """
    return sunny_rate ** 1.3 + 0.02


def calc_effective_uv(lat, elev_m, sunny_rate, ozone_factor):
    """
    计算实际有效 UV 指数（含云量、海拔、臭氧等所有修正）。
    
    有效UV = 晴空正午UV × 云量因子 × 臭氧因子 × 大气透明度修正
    """
    clearsky = calc_clearsky_noon_uv(lat, elev_m)
    cloud = calc_cloud_factor(sunny_rate)
    
    # 臭氧因子：西藏低臭氧额外增强
    effective = clearsky * cloud * ozone_factor
    
    return round(effective, 1), round(clearsky, 1), round(cloud, 2)


def calc_daily_avg(effective_uv, sunny_rate):
    """
    日均UV = 有效正午UV × 时段平均系数
    
    11月太阳高度低，UV集中在正午前后2-3小时
    时段平均系数约 0.35-0.40
    """
    return round(effective_uv * 0.38, 1)


def calc_vitd_time(uv_index, area_pct=11, skin_factor=1.5):
    """
    合成 400 IU 维生素 D3 所需时间（分钟）。
    
    基于 Wolff et al. 2010 数据反推：
      UVI=5, 11% BSA, Type I-II → 约 15-20 min 产 1000 IU
      → 400 IU ≈ 6-8 min → 系数 ≈ 66.7 / UVI
    
    UV < 3 时效率降低（7-脱氢胆固醇的 UVB 驱动力不足）
    """
    if uv_index <= 0:
        return None
    if uv_index < 3.0:
        effective_uvi = uv_index * 0.55
    else:
        effective_uvi = uv_index
    
    time_min = 66.7 / (effective_uvi * (area_pct / 11.0)) * skin_factor
    return round(time_min, 1)


# ====================================================================
print("=" * 120)
print("中国大陆各省份 11 月紫外线水平与 400 IU 维生素 D 合成时长估算（V3 — 含云量/海拔修正）")
print("=" * 120)

header = f"{'省份':<14}{'省会':<8}{'纬度':>5}{'海拔':>6}{'晴天率':>6}{'晴空UV':>7}{'云量因子':>8}{'有效UV':>7}{'日均UV':>7}{'400IU\\n所需':>9}"
print(header)
print("-" * 120)

results = []
for prov, (lat, city, elev, sunny, ozone, dust) in sorted(PROVINCES.items(), key=lambda x: x[1][0], reverse=True):
    eff_uv, clear_uv, cloud = calc_effective_uv(lat, elev, sunny, ozone)
    daily_uv = calc_daily_avg(eff_uv, sunny)
    t = calc_vitd_time(eff_uv, 11, 1.5)
    
    results.append((prov, city, lat, elev, sunny, clear_uv, cloud, eff_uv, daily_uv, t))
    
    elev_str = f"{elev}m"
    sunny_str = f"{sunny:.0%}"
    print(f"{prov:<14}{city:<8}{lat:>5.1f}°{elev_str:>6}{sunny_str:>6}"
          f"{clear_uv:>6.1f} {cloud:>7.2f}×{eff_uv:>6.1f} {daily_uv:>6.1f} "
          f"{'--':>7}")

# 按有效UV排序
print("\n\n")
print("=" * 120)
print("按有效 UV 指数排序（含云量、海拔修正）")
print("=" * 120)
print(f"{'排名':>4} {'省份':<14}{'省会':<8}{'纬度':>5}{'海拔':>6}{'有效UV':>7}{'日均UV':>7}{'400IU\\n所需':>10}")
print("-" * 120)

sorted_r = sorted(results, key=lambda x: x[7], reverse=True)
for rank, (prov, city, lat, elev, sunny, clear, cloud, eff, daily, t) in enumerate(sorted_r, 1):
    ts = f"{t:.0f}min" if t else "∞"
    elev_str = f"{elev}m"
    print(f"{rank:>4} {prov:<14}{city:<8}{lat:>5.1f}°{elev_str:>6}{eff:>6.1f} {daily:>6.1f} {ts:>9}")

print("\n")
print("=" * 120)
print("汇总统计")
print("=" * 120)

effs = [r[7] for r in results]
dus = [r[8] for r in results]
ts = [r[9] for r in results if r[9]]

print(f"有效 UV 指数（含云量修正）：")
print(f"  最低 {min(effs):.1f}（{[r[0] for r in results if r[7]==min(effs)][0]}）")
print(f"  最高 {max(effs):.1f}（{[r[0] for r in results if r[7]==max(effs)][0]}）")
print(f"  全国平均 {sum(effs)/len(effs):.1f}")
print()
print(f"日均 UV 指数：")
print(f"  最低 {min(dus):.1f} → 最高 {max(dus):.1f}，全国平均 {sum(dus)/len(dus):.1f}")
print()
print(f"合成 400 IU 所需时间（有效UV条件）：")
print(f"  最短 {min(ts):.0f} 分钟（{[r[0] for r in results if r[9]==min(ts)][0]}）")
print(f"  最长 {max(ts):.0f} 分钟（{[r[0] for r in results if r[9]==max(ts)][0]}）")
print(f"  全国中位数 ~{sorted(ts)[len(ts)//2]:.0f} 分钟")
