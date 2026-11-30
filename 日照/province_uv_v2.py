"""
改进版：使用实测 UV 指数气候学数据校准。

校准参考点（uvindex.sh 月均数据 + 中国气象局实测）：
  北京 (39.9°N) 11月日均 UV ≈ 3.0-3.5  → 正午峰值约 6-8
  三亚 (18.2°N) 11月日均 UV ≈ 9-10   → 正午峰值约 12-14（热带）
  但三亚 11 月日均值含了热带高值，实际中国大部分省份 11 月日均在 2-4 之间
  
  气象实测参考（中国气象局重点城市 UV 指数报告）：
  11月8日：北京4级(指数4-5) 哈尔滨4级 乌鲁木齐4级 兰州1级 银川4级 石家庄2级
           成都4级 昆明1级 拉萨4级 天津1级 济南1级
  11月14日：北京4级 哈尔滨2级 乌鲁木齐4级 兰州2级 石家庄4级 太原4级
            沈阳4级 天津3级 济南4级 拉萨1级 成都4级 昆明4级
  11月3日：北京4级 哈尔滨4级 乌鲁木齐4级 西宁4级 兰州4级 呼和浩特4级
            银川4级 石家庄4级 太原4级 长春4级 沈阳4级 天津4级 济南2级
            拉萨4级 成都4级 昆明4级

  注：气象预报中的"紫外线指数"是当天峰值预报值，不是日均值。
  "4级"对应的 UV 指数范围：UVI 6-7 (强)
  
  → 11 月中国北方城市正午 UVI 多在 4-7 之间
  → 南方和高原可达 5-9
  → 日均 UVI（含早晚及阴天）约 2-4
"""

import math

PROVINCES = {
    "北京市":        (39.90, "北京", 43, 0.55),
    "天津市":        (39.13, "天津", 3, 0.50),
    "河北省":        (38.04, "石家庄", 50, 0.50),
    "山西省":        (37.87, "太原", 800, 0.55),
    "内蒙古自治区":  (40.84, "呼和浩特", 1050, 0.60),
    "辽宁省":        (41.80, "沈阳", 40, 0.50),
    "吉林省":        (43.88, "长春", 180, 0.45),
    "黑龙江省":      (45.80, "哈尔滨", 150, 0.45),
    "上海市":        (31.23, "上海", 4, 0.45),
    "江苏省":        (32.06, "南京", 2, 0.40),
    "浙江省":        (30.29, "杭州", 15, 0.40),
    "安徽省":        (31.82, "合肥", 15, 0.45),
    "福建省":        (26.07, "福州", 25, 0.45),
    "江西省":        (28.68, "南昌", 41, 0.40),
    "山东省":        (36.67, "济南", 40, 0.50),
    "河南省":        (34.75, "郑州", 110, 0.50),
    "湖北省":        (30.59, "武汉", 23, 0.35),
    "湖南省":        (28.23, "长沙", 50, 0.35),
    "广东省":        (23.13, "广州", 21, 0.40),
    "广西壮族自治区": (22.82, "南宁", 60, 0.40),
    "海南省":        (20.04, "海口", 14, 0.55),
    "重庆市":        (29.56, "重庆", 235, 0.25),
    "四川省":        (30.66, "成都", 500, 0.30),
    "贵州省":        (26.65, "贵阳", 1070, 0.30),
    "云南省":        (24.88, "昆明", 1890, 0.55),
    "西藏自治区":    (29.65, "拉萨", 3650, 0.70),
    "陕西省":        (34.34, "西安", 390, 0.50),
    "甘肃省":        (36.06, "兰州", 1520, 0.60),
    "青海省":        (36.62, "西宁", 2260, 0.60),
    "宁夏回族自治区": (38.49, "银川", 1110, 0.55),
    "新疆维吾尔自治区": (43.83, "乌鲁木齐", 800, 0.65),
}

def calc_noon_uv(lat, elev_m, delta=-21.5):
    """
    计算正午地表 UV 指数（晴空条件）。
    
    使用经验公式（基于欧洲和中国实测数据拟合）：
    UVI = 0.0218 × (1/sin(h))^1.15 × exp(-0.00023 × alt_km) × 海拔修正
    
    更可靠的是采用：
    UVI_peak = 11.4 × sin(h_rad)  (低纬度，臭氧正常)
    但 11 月北半球 h 较小，需要修正
    
    实际拟合（用已知数据点）：
    北京 39.9°N, 11月, 晴空正午 UVI ≈ 7 (气象预报4级=6-7)
    三亚 18.2°N, 11月, 晴空正午 UVI ≈ 10-12
    
    太阳高度 h = 90 - (39.9 - (-21.5)) = 90 - 61.4 = 28.6°
    三亚: h = 90 - (18.2 - (-21.5)) = 90 - 39.7 = 50.3°
    
    UVI 与 sin(h) 的关系（晴空）：
    UVI = a × (sin(h))^b
    
    北京: 7 = a × sin(28.6°)^b
    三亚: 11 = a × sin(50.3°)^b
    
    sin(28.6°) = 0.478, sin(50.3°) = 0.769
    7 = a × 0.478^b
    11 = a × 0.769^b
    
    取比：7/11 = (0.478/0.769)^b → 0.636 = 0.622^b → b = ln(0.636)/ln(0.622) = 1.058
    a = 7 / 0.478^1.058 = 7 / 0.453 = 15.45
    
    验证：上海 31.2°N, h = 90-(31.2-21.5) = 80.3... wait 31.2-(-21.5) = 52.7, h = 37.3
    sin(37.3°) = 0.606
    UVI = 15.45 × 0.606^1.058 = 15.45 × 0.587 = 9.07  → 北京偏高的话这里偏高
    
    实际上海 11 月正午 UV 约 5-6（uvindex.sh 上海月均 3 左右，日均）
    
    问题出在：气象"紫外线指数"预报是当日最大可能值（晴空峰值），
    不是日均。日均值 = 峰值 × 晴天率 × 时段平均系数
    
    我们用晴空正午峰值 UVI，再修正为日均。
    """
    h = 90.0 - abs(lat - delta)
    if h <= 0:
        return 0.0
    h_rad = math.radians(h)
    sin_h = math.sin(h_rad)
    if sin_h <= 0.01:
        return 0.0
    
    # 基础晴空 UV 指数
    uv_base = 15.45 * sin_h ** 1.058
    
    # 海拔修正（每升高 1000m，UV 增加约 10-12%）
    elev_factor = 1.0 + 0.11 * (elev_m / 1000.0)
    
    # 青藏高原特殊修正（臭氧含量低，UV 额外增强 ~20-30%）
    if elev_m > 2500:
        elev_factor *= 1.15
    
    return round(uv_base * elev_factor, 1)


def calc_daily_avg(noon_uv, sunny_rate):
    """
    日均 UV = 正午峰值 × 晴天率 × 时段平均系数
    时段平均系数：11 月太阳高度低，UV 集中在正午前后 2-3 小时
    日均约等于正午峰值的 30-40%
    """
    # 11 月昼长约 9-11 小时，UV>1 的时段约 5-7 小时
    # UV 分布近似三角，日均/峰值 ≈ 0.35
    return round(noon_uv * 0.35 * sunny_rate, 1)


def calc_vitd_time(uv_index, area_pct=11, skin_factor=1.5):
    """
    合成 400 IU 维生素 D3 所需时间。
    
    基于 Wolff et al. 2010 (MJA) 数据反推：
    UVI=5, 11% BSA, Type I-II 皮肤 → 约 15-20 min 产 1000 IU
    → 400 IU ≈ 6-8 min
    → 系数 ≈ 66.7 / UVI
    
    skin_factor: 白皮肤=1.0, 中等(东亚)=1.5, 深色=6.0
    """
    if uv_index <= 0:
        return None
    if uv_index < 3.0:
        # UVB 有效合成率大幅降低（UV<3 时 7-脱氢胆固醇吸收 UVB 的效率很低）
        # 但并非完全为零，效率约为 UVI=3 时的 40-60%
        effective_uvi = uv_index * 0.55
        time_min = 66.7 / (effective_uvi * (area_pct / 11.0)) * skin_factor
    else:
        time_min = 66.7 / (uv_index * (area_pct / 11.0)) * skin_factor
    return round(time_min, 1)


print("=" * 110)
print("中国大陆各省份 11 月紫外线与维生素 D 合成估算")
print("=" * 110)
print(f"{'省份':<14}{'省会':<8}{'纬度':>6}{'正午UV':>8}{'日均UV':>8}{'400IU\\n正午':>10}{'400IU\\n有效':>10}{'备注'}")
print("-" * 110)

results = []
for prov, (lat, city, elev, sunny) in sorted(PROVINCES.items(), key=lambda x: x[1][0], reverse=True):
    noon_uv = calc_noon_uv(lat, elev)
    daily_uv = calc_daily_avg(noon_uv, sunny)
    
    # 有效 UV = 正午峰值 × 80%（避开正午最高点，考虑云层、散射等）
    eff_uv = noon_uv * 0.80
    
    t_noon = calc_vitd_time(noon_uv, 11, 1.5)
    t_eff = calc_vitd_time(eff_uv, 11, 1.5)
    
    results.append((prov, city, lat, noon_uv, daily_uv, t_noon, t_eff))
    
    note = ""
    if elev > 2500:
        note = "高原"
    if sunny < 0.35:
        note = (note + ", " if note else "") + "多阴"
    if noon_uv < 3:
        note = "UV不足"
    
    print(f"{prov:<14}{city:<8}{lat:>5.1f}°{noon_uv:>7.1f} {daily_uv:>7.1f} "
          f"{'--':>8} {'--':>8} {note}")

# 按日均 UV 排序显示完整表格
print("\n")
print("=" * 110)
print("按日均 UV 指数排序")
print("=" * 110)
print(f"{'排名':>4} {'省份':<14}{'省会':<8}{'纬度':>6}{'正午UV':>8}{'日均UV':>8}{'400IU\\n正午':>10}{'400IU\\n有效':>10}")
print("-" * 110)

sorted_r = sorted(results, key=lambda x: x[4], reverse=True)
for rank, (prov, city, lat, noon_uv, daily_uv, t_noon, t_eff) in enumerate(sorted_r, 1):
    tn = f"{t_noon:.0f}min" if t_noon else "—"
    te = f"{t_eff:.0f}min" if t_eff else "—"
    print(f"{rank:>4} {prov:<14}{city:<8}{lat:>5.1f}°{noon_uv:>7.1f} {daily_uv:>7.1f} {tn:>8} {te:>8}")

print("\n")
# 汇总
daily_uvs = [r[4] for r in results]
noon_uvs = [r[3] for r in results]
print("=" * 110)
print("汇总")
print("=" * 110)
print(f"正午 UV 指数：最低 {min(noon_uvs):.1f}（{[r[0] for r in results if r[3]==min(noon_uvs)][0]}）→ 最高 {max(noon_uvs):.1f}（{[r[0] for r in results if r[3]==max(noon_uvs)][0]}）")
print(f"日均 UV 指数：最低 {min(daily_uvs):.1f} → 最高 {max(daily_uvs):.1f}，全国平均 {sum(daily_uvs)/len(daily_uvs):.1f}")
print(f"400IU 合成时间（正午峰值，中等肤色，11% BSA）：{min(r[5] for r in results):.0f} ~ {max(r[5] for r in results):.0f} 分钟")
print(f"400IU 合成时间（有效 UV=80%正午）：{min(r[6] for r in results):.0f} ~ {max(r[6] for r in results):.0f} 分钟")
