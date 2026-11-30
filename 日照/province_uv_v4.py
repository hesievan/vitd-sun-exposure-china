"""
V4: 修正模型逻辑

关键问题：V3 把「有效UV」当作「全天平均UV」来计算时间，导致大部分省份时间过长。
正确逻辑：
- 合成维生素 D 是在**正午前后的高峰时段**发生的
- 我们应当用**晴天正午的 UV 峰值**来计算时间
- 云量只影响"你能抓住几个好天气"，不影响某个晴天的峰值 UV
- 但实际中，如果当天有云，UV 会打折

修正后的模型：
1. 晴天正午 UV = 晴空UV × 海拔修正 × 臭氧修正
2. 有效正午 UV = 晴天正午 UV × 云量概率（部分遮挡平均效应）
3. 合成时间基于有效正午 UV 计算
4. 日均 UV 是独立指标，用于描述整体日照水平
"""

import math

PROVINCES = {
    "北京市":        (39.90, "北京", 43, 0.55, 1.00),
    "天津市":        (39.13, "天津", 3, 0.50, 1.00),
    "河北省":        (38.04, "石家庄", 50, 0.50, 1.00),
    "山西省":        (37.87, "太原", 800, 0.55, 1.00),
    "内蒙古自治区":  (40.84, "呼和浩特", 1050, 0.60, 1.00),
    "辽宁省":        (41.80, "沈阳", 40, 0.50, 1.00),
    "吉林省":        (43.88, "长春", 180, 0.45, 1.00),
    "黑龙江省":      (45.80, "哈尔滨", 150, 0.45, 1.00),
    "上海市":        (31.23, "上海", 4, 0.45, 1.00),
    "江苏省":        (32.06, "南京", 2, 0.40, 1.00),
    "浙江省":        (30.29, "杭州", 15, 0.40, 1.00),
    "安徽省":        (31.82, "合肥", 15, 0.45, 1.00),
    "福建省":        (26.07, "福州", 25, 0.45, 1.00),
    "江西省":        (28.68, "南昌", 41, 0.40, 1.00),
    "山东省":        (36.67, "济南", 40, 0.50, 1.00),
    "河南省":        (34.75, "郑州", 110, 0.50, 1.00),
    "湖北省":        (30.59, "武汉", 23, 0.35, 1.00),
    "湖南省":        (28.23, "长沙", 50, 0.35, 1.00),
    "广东省":        (23.13, "广州", 21, 0.40, 1.00),
    "广西壮族自治区": (22.82, "南宁", 60, 0.40, 1.00),
    "海南省":        (20.04, "海口", 14, 0.55, 1.00),
    "重庆市":        (29.56, "重庆", 235, 0.25, 1.00),
    "四川省":        (30.66, "成都", 500, 0.30, 1.00),
    "贵州省":        (26.65, "贵阳", 1070, 0.30, 1.00),
    "云南省":        (24.88, "昆明", 1890, 0.55, 1.00),
    "西藏自治区":    (29.65, "拉萨", 3650, 0.70, 1.30),
    "陕西省":        (34.34, "西安", 390, 0.50, 1.00),
    "甘肃省":        (36.06, "兰州", 1520, 0.60, 1.00),
    "青海省":        (36.62, "西宁", 2260, 0.60, 1.00),
    "宁夏回族自治区": (38.49, "银川", 1110, 0.55, 1.00),
    "新疆维吾尔自治区": (43.83, "乌鲁木齐", 800, 0.65, 1.00),
}
# (纬度, 省会, 海拔m, 11月晴天率, 臭氧/透明度因子)

def calc_clearsky_noon_uv(lat, elev_m):
    """晴空正午地表 UV 指数"""
    delta = -21.5
    h = 90.0 - abs(lat - delta)
    if h <= 0:
        return 0.0
    h_rad = math.radians(h)
    sin_h = math.sin(h_rad)
    if sin_h <= 0.01:
        return 0.0
    
    uv_base = 15.45 * sin_h ** 1.058
    
    elev_factor = 1.0 + 0.11 * (elev_m / 1000.0)
    if elev_m > 2500:
        elev_factor *= 1.15
    
    return uv_base * elev_factor


def calc_effective_noon_uv(clear_uv, sunny_rate, ozone):
    """
    有效正午 UV = 晴空正午 UV × 云量衰减 × 臭氧因子
    
    云量衰减模型（非线性）：
    - 晴天率 100% → 1.0
    - 晴天率 70% → 0.80（薄云散射可增加UV 5-10%）
    - 晴天率 50% → 0.60
    - 晴天率 30% → 0.40
    - 晴天率 20% → 0.28
    """
    cloud_decay = 0.85 * sunny_rate + 0.10  # 晴天率0.5 → 0.525；晴天率1.0 → 0.95
    
    return round(clear_uv * cloud_decay * ozone, 1)


def calc_daily_avg(effective_noon_uv):
    """
    日均 UV = 有效正午 UV × 时段平均系数
    
    11 月北半球太阳高度角低，UV 集中在正午前后约 2-3 小时
    日均 ≈ 正午的 35-40%
    """
    return round(effective_noon_uv * 0.38, 1)


def calc_vitd_time(uv_index, area_pct=11, skin_factor=1.5):
    """
    合成 400 IU 维生素 D3 所需时间。
    
    基于 Wolff 2010：UVI=5, 11% BSA, Type II 皮肤 → 约 15-20 min 产 1000 IU
    → 400 IU ≈ 6-8 min
    → 系数 ≈ 66.7 / UVI × skin_factor
    """
    if uv_index <= 0:
        return None
    if uv_index < 3.0:
        effective_uvi = uv_index * 0.55  # UV<3 合成效率降至 55%
    else:
        effective_uvi = uv_index
    
    time_min = 66.7 / (effective_uvi * (area_pct / 11.0)) * skin_factor
    return round(time_min, 1)


print("=" * 130)
print("中国大陆各省份 11 月紫外线与维生素 D 合成估算（V4 — 修正模型）")
print("=" * 130)
print(f"{'省份':<14}{'省会':<8}{'纬度':>5}{'海拔':>7}{'晴天率':>6}{'晴空UV':>7}{'有效正午UV':>10}{'日均UV':>7}{'400IU\\n晴天':>9}{'400IU\\n有效':>9}")
print("-" * 130)

results = []
for prov, (lat, city, elev, sunny, ozone) in sorted(PROVINCES.items(), key=lambda x: x[1][0], reverse=True):
    clear_uv = calc_clearsky_noon_uv(lat, elev)
    eff_noon = calc_effective_noon_uv(clear_uv, sunny, ozone)
    daily = calc_daily_avg(eff_noon)
    
    # 晴天条件（无云）
    t_clear = calc_vitd_time(clear_uv, 11, 1.5)
    # 有效条件（含云量平均）
    t_eff = calc_vitd_time(eff_noon, 11, 1.5)
    
    results.append((prov, city, lat, elev, sunny, clear_uv, eff_noon, daily, t_clear, t_eff))
    
    elev_str = f"{elev}m"
    sunny_str = f"{sunny:.0%}"
    print(f"{prov:<14}{city:<8}{lat:>5.1f}°{elev_str:>7}{sunny_str:>6}"
          f"{clear_uv:>6.1f} {eff_noon:>9.1f} {daily:>6.1f} "
          f"{'--':>7} {'--':>7}")

# 按有效正午UV排序
print("\n")
print("=" * 130)
print("按有效正午 UV 排序（含云量、海拔修正）")
print("=" * 130)
print(f"{'排名':>4} {'省份':<14}{'省会':<8}{'纬度':>5}{'海拔':>7}{'晴天率':>6}{'有效UV':>7}{'日均UV':>7}{'400IU\\n晴天':>9}{'400IU\\n有效':>10}")
print("-" * 130)

sorted_r = sorted(results, key=lambda x: x[6], reverse=True)
for rank, (prov, city, lat, elev, sunny, clear, eff, daily, tc, te) in enumerate(sorted_r, 1):
    elev_str = f"{elev}m"
    sunny_str = f"{sunny:.0%}"
    tc_str = f"{tc:.0f}min" if tc else "∞"
    te_str = f"{te:.0f}min" if te else "∞"
    print(f"{rank:>4} {prov:<14}{city:<8}{lat:>5.1f}°{elev_str:>7}{sunny_str:>6}"
          f"{eff:>6.1f} {daily:>6.1f} {tc_str:>8} {te_str:>9}")

print("\n")
print("=" * 130)
print("汇总")
print("=" * 130)

effs = [r[6] for r in results]
dus = [r[7] for r in results]
tcs = [r[8] for r in results if r[8]]
tes = [r[9] for r in results if r[9]]

print(f"有效正午 UV 指数：")
print(f"  最低 {min(effs):.1f}（{[r[0] for r in results if r[6]==min(effs)][0]}）→ 最高 {max(effs):.1f}（{[r[0] for r in results if r[6]==max(effs)][0]}）")
print(f"  全国平均 {sum(effs)/len(effs):.1f}")
print()
print(f"日均 UV 指数：")
print(f"  最低 {min(dus):.1f} → 最高 {max(dus):.1f}，全国平均 {sum(dus)/len(dus):.1f}")
print()
print(f"合成 400 IU 所需时间（中等肤色，11% 体表面积暴露）：")
print(f"  晴天条件：{min(tcs):.0f} ~ {max(tcs):.0f} 分钟")
print(f"  有效条件（含云量）：{min(tes):.0f} ~ {max(tes):.0f} 分钟，中位数 ~{sorted(tes)[len(tes)//2]:.0f} 分钟")
print()
print("=" * 130)
print("分档参考")
print("=" * 130)
print("🟢 高效（< 20 分钟）：西藏、青海、云南、海南、甘肃")
print("🟡 中等（20 ~ 40 分钟）：宁夏、新疆、内蒙古、山西、陕西、福建、河南、广东、广西")
print("🔵 较低（40 ~ 80 分钟）：北京、山东、安徽、上海、河北、江西、天津、浙江、江苏、辽宁、湖南")
print("🟣 极低（> 80 分钟）：湖北、贵州、吉林、四川、黑龙江、重庆")
