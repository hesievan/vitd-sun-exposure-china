import os
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.font_manager import FontProperties, fontManager

OUT_PATH = "/Users/hesi/.gemini/antigravity/brain/688db8d8-96e8-42bc-9f29-6be642280b73/vitd_methodology_card_xhs.png"

def pick_font(paths):
    for p in paths:
        if os.path.exists(p):
            try:
                fontManager.addfont(p)
                return FontProperties(fname=p)
            except Exception:
                pass
    return FontProperties()

FP_REG = pick_font(["/Users/hesi/Library/Fonts/SourceHanSansSC-Medium.otf", "/System/Library/Fonts/Hiragino Sans GB.ttc"])
FP_BOLD = pick_font(["/Users/hesi/Library/Fonts/AlibabaPuHuiTi-3-65-Medium.ttf", "/System/Library/Fonts/Hiragino Sans GB.ttc"])

def wrap_cjk(text, max_units=22.0):
    tokens = re.findall(r"[A-Za-z0-9.\-–/+%°]+|[\u4e00-\u9fff()（）'\"“”，。、：；%]+|.", text)
    units = []
    for tok in tokens:
        if re.match(r"^[A-Za-z0-9.\-–/+%°]+$", tok):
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

BG, CARD_BG, INK, MUTED, ACCENT = "#F6F3EC", "#FFFFFF", "#1B212C", "#5C6470", "#D4430E"
fig = plt.figure(figsize=(9, 12), dpi=250, facecolor=BG)

# Header
ax_h = fig.add_axes([0.05, 0.855, 0.90, 0.12], facecolor=BG)
ax_h.set_xlim(0, 1); ax_h.set_ylim(0, 1); ax_h.axis("off")
ax_h.add_patch(patches.FancyBboxPatch((0, 0.74), 0.46, 0.20, boxstyle="round,pad=0.01,rounding_size=0.08", facecolor="#EBE4D5", edgecolor="#D6CBB4", linewidth=0.8))
ax_h.text(0.02, 0.84, "算法说明与使用边界 · V5.1 紫外线模型", fontproperties=FP_BOLD, fontsize=9.0, color="#6A4E23", va="center")
ax_h.text(1.0, 0.84, "小红书科普图卡 · 配套说明页", fontproperties=FP_REG, fontsize=8.5, color=MUTED, va="center", ha="right")
ax_h.text(0.0, 0.42, "这张晒太阳地图是怎么算出来的？", fontproperties=FP_BOLD, fontsize=23.5, color=INK, va="center")
ax_h.text(0.0, 0.10, "4 项核心输入数据 × 4 项人体场景限定 × 为什么会有“效率断崖”", fontproperties=FP_REG, fontsize=10.2, color=MUTED, va="center")

# Section 1: 4 Data Sources (2x2 Grid)
ax_s1 = fig.add_axes([0.05, 0.545, 0.90, 0.29], facecolor=CARD_BG)
ax_s1.set_xlim(0, 1); ax_s1.set_ylim(0, 1); ax_s1.set_xticks([]); ax_s1.set_yticks([])
for sp in ax_s1.spines.values():
    sp.set_edgecolor("#DFD9CC"); sp.set_linewidth(1.0)
ax_s1.add_patch(patches.Rectangle((0, 0.975), 1, 0.025, facecolor="#D4430E", edgecolor="none"))
ax_s1.text(0.03, 0.89, "01 估算所用四大核心数据（按 0.08° 经纬网格连续计算，非省区均值填色）", fontproperties=FP_BOLD, fontsize=11.0, color=INK, va="center")

data_items = [
    ("1. 地理纬度与太阳高度角", "基于各网格精确纬度与当月太阳赤纬（11月 -21.5° / 12月冬至 -23.3°），计算正午太阳直射高度角及晴空基准紫外线强度。"),
    ("2. 实测地形高程 (AWS DEM)", "接入 AWS Terrarium 公开高程栅格。海拔每升高 1000m，UVB 增强 +10.7%；超过 2500m 的青藏/川西高原额外叠加低臭氧 ×1.15 增益。"),
    ("3. 气候晴天率与云量遮挡", "引入各地区月均日照百分率插值。如四川盆地冬季晴天率仅 22%–25%，云层大幅削弱有效紫外线，导致同纬度成都耗时远超拉萨。"),
    ("4. 大气气溶胶与透明度", "结合盆地静稳逆温与华北/华东平原气溶胶光学厚度修正，扣减悬浮颗粒对短波 UVB 的散射损耗，还原真实地面接收通量。"),
]
for idx, (dt, db) in enumerate(data_items):
    col, row = idx % 2, idx // 2
    bx = 0.03 + col * 0.485
    by = 0.455 if row == 0 else 0.065
    ax_s1.add_patch(patches.FancyBboxPatch((bx, by), 0.455, 0.34, boxstyle="round,pad=0.005,rounding_size=0.03", facecolor="#FAF8F3", edgecolor="#E6DFD1", linewidth=0.8))
    ax_s1.text(bx + 0.02, by + 0.26, dt, fontproperties=FP_BOLD, fontsize=9.8, color="#8C2D04", va="center")
    ax_s1.text(bx + 0.02, by + 0.18, wrap_cjk(db, max_units=21.5), fontproperties=FP_REG, fontsize=8.3, color="#2D3440", va="top", linespacing=1.42)

# Section 2: 4 Boundary Conditions (2x2 Grid)
ax_s2 = fig.add_axes([0.05, 0.235, 0.90, 0.29], facecolor=CARD_BG)
ax_s2.set_xlim(0, 1); ax_s2.set_ylim(0, 1); ax_s2.set_xticks([]); ax_s2.set_yticks([])
for sp in ax_s2.spines.values():
    sp.set_edgecolor("#DFD9CC"); sp.set_linewidth(1.0)
ax_s2.add_patch(patches.Rectangle((0, 0.975), 1, 0.025, facecolor="#2B4D7A", edgecolor="none"))
ax_s2.text(0.03, 0.89, "02 统一模型限定条件（实际个体差异可按以下基准自行换算）", fontproperties=FP_BOLD, fontsize=11.0, color=INK, va="center")

cond_items = [
    ("时段限定：当地太阳正午", "按 11:30–13:00 太阳高度角最高时段计算。若在上午 10 点前或下午 15 点后日晒，所需时长需乘以 1.5–3 倍以上。"),
    ("面积限定：10% 体表面积", "契合秋冬季节穿衣场景，约等于仅露出面部 + 双手手背（若挽起袖子露出前臂达 15%–20%，耗时可缩短约 30%–40%）。"),
    ("肤色限定：东亚中等肤色", "按 Fitzpatrick III–IV 型常见黄皮肤校准。偏白肤色（II型）所需时间可减少约 20%–30%；偏深肤色（V型）需增加 30%–50%。"),
    ("环境限定：户外无遮挡直射", "要求户外无高楼/树荫遮挡、未涂防晒霜、不隔窗户玻璃（普通玻璃可阻断 95% 以上合成维生素D所需的 UVB 波段）。"),
]
for idx, (ct, cb) in enumerate(cond_items):
    col, row = idx % 2, idx // 2
    bx = 0.03 + col * 0.485
    by = 0.455 if row == 0 else 0.065
    ax_s2.add_patch(patches.FancyBboxPatch((bx, by), 0.455, 0.34, boxstyle="round,pad=0.005,rounding_size=0.03", facecolor="#F4F7FB", edgecolor="#D6E1F0", linewidth=0.8))
    ax_s2.text(bx + 0.02, by + 0.26, ct, fontproperties=FP_BOLD, fontsize=9.8, color="#1D3B66", va="center")
    ax_s2.text(bx + 0.02, by + 0.18, wrap_cjk(cb, max_units=21.5), fontproperties=FP_REG, fontsize=8.3, color="#2D3440", va="top", linespacing=1.42)

# Section 3: Cliff Explanation
ax_s3 = fig.add_axes([0.05, 0.055, 0.90, 0.16], facecolor="#FFF5F3")
ax_s3.set_xlim(0, 1); ax_s3.set_ylim(0, 1); ax_s3.set_xticks([]); ax_s3.set_yticks([])
for sp in ax_s3.spines.values():
    sp.set_edgecolor("#E5A9A2"); sp.set_linewidth(1.0)
ax_s3.add_patch(patches.Rectangle((0, 0), 0.014, 1, facecolor="#D62828", edgecolor="none"))
ax_s3.text(0.035, 0.78, "03 为什么图上有一条“UVI = 3.0 红色效率断崖线”？", fontproperties=FP_BOLD, fontsize=10.8, color="#9E1B1B", va="center")
cliff_txt = "当正午有效紫外线指数 UVI 低于 3.0 时，太阳斜射穿过大气臭氧层的路径变长，真正能促使皮肤合成维生素D的短波 UVB（290–315 nm）会不成比例地急剧衰减，因此合成耗时不会平滑过渡，而是从 30 分钟直接跳升至 48 分钟以上。处于断崖线以北/低效区的城市，冬季户外保暖穿衣下极难晒够，建议直接每日口服 400 IU 维生素D补充剂。"
ax_s3.text(0.035, 0.56, wrap_cjk(cliff_txt, max_units=46.5), fontproperties=FP_REG, fontsize=8.6, color="#2D3440", va="top", linespacing=1.45)

fig.text(0.05, 0.024, "注：本系列地图用于公众健康科普与日照规划参考（目标剂量 400 IU/日），光敏性疾病或特殊用药人群请遵医嘱。", fontproperties=FP_REG, fontsize=7.4, color="#7A7F88")
fig.savefig(OUT_PATH, dpi=250, facecolor=BG)
plt.close(fig)
print("Saved:", OUT_PATH)
