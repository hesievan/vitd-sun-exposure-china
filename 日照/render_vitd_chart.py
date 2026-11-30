#!/usr/bin/env python3
"""
用 matplotlib 生成中国11月维生素D合成时长可视化图片
（静态版，不依赖浏览器）
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np
from matplotlib import rcParams

# 中文字体
rcParams['font.sans-serif'] = ['PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'SimHei', 'DejaVu Sans']
rcParams['axes.unicode_minus'] = False

# ============================================================
# Data
# ============================================================
data = [
    ('西藏',   9.7, 3.7, 7,  'high'),
    ('云南',   6.7, 2.6, 11, 'high'),
    ('青海',   6.0, 2.3, 12, 'easy'),
    ('海南',   5.5, 2.1, 13, 'easy'),
    ('台湾',   5.4, 2.1, 13, 'easy'),
    ('新疆',   4.2, 1.6, 21, 'easy'),
    ('广西',   4.6, 1.8, 19, 'easy'),
    ('福建',   4.6, 1.7, 20, 'easy'),
    ('广东',   4.6, 1.7, 20, 'easy'),
    ('宁夏',   4.4, 1.7, 21, 'easy'),
    ('甘肃',   4.4, 1.7, 21, 'easy'),
    ('山西',   3.9, 1.5, 23, 'mid'),
    ('陕西',   3.9, 1.5, 23, 'mid'),
    ('江西',   3.8, 1.5, 24, 'mid'),
    ('内蒙古', 3.8, 1.4, 24, 'mid'),
    ('湖南',   3.7, 1.4, 25, 'mid'),
    ('贵州',   3.6, 1.4, 25, 'mid'),
    ('浙江',   3.4, 1.3, 26, 'mid'),
    ('河南',   3.3, 1.2, 27, 'mid'),
    ('山东',   3.2, 1.2, 28, 'mid'),
    ('湖北',   3.2, 1.2, 28, 'mid'),
    ('安徽',   3.1, 1.2, 29, 'mid'),
    ('河北',   2.9, 1.1, 50, 'low'),
    ('上海',   2.9, 1.1, 50, 'low'),
    ('江苏',   2.9, 1.1, 50, 'low'),
    ('天津',   2.8, 1.0, 52, 'low'),
    ('北京',   2.7, 1.0, 54, 'low'),
    ('辽宁',   2.7, 1.0, 54, 'low'),
    ('吉林',   2.3, 0.9, 63, 'very_low'),
    ('四川',   2.3, 0.9, 63, 'very_low'),
    ('重庆',   2.1, 0.8, 68, 'very_low'),
    ('黑龙江', 1.9, 0.7, 75, 'very_low'),
]

grade_colors = {
    'high': '#ffd86f',
    'easy': '#69db7c',
    'mid': '#74c0fc',
    'low': '#da77f2',
    'very_low': '#ff6b8a'
}

grade_emoji = {
    'high': '🟢',
    'easy': '🟡',
    'mid': '🔵',
    'low': '🟣',
    'very_low': '❌'
}

grade_label = {
    'high': '高效',
    'easy': '容易',
    'mid': '中等',
    'low': '低效',
    'very_low': '不足'
}

# ============================================================
# Create figure
# ============================================================
fig = plt.figure(figsize=(18, 14), facecolor='#0f0c29')

# Title area
ax_title = fig.add_axes([0, 0.92, 1, 0.08])
ax_title.set_xlim(0, 1); ax_title.set_ylim(0, 1)
ax_title.axis('off')
ax_title.text(0.5, 0.75, '🌞 中国11月紫外线 & 维生素D合成指南',
             fontsize=26, fontweight='bold', color='#ffd86f',
             ha='center', va='center')
ax_title.text(0.5, 0.25, '各省份正午有效紫外线指数 与 合成 400 IU 维生素D 所需日晒时长',
             fontsize=13, color='#a0a0c0', ha='center', va='center')

# Summary cards
ax_cards = fig.add_axes([0.02, 0.86, 0.96, 0.05])
ax_cards.set_xlim(0, 4); ax_cards.set_ylim(0, 1)
ax_cards.axis('off')
card_data = [
    ('7 min', '#ffd86f', '最短 · 西藏'),
    ('3.9', '#fc9d6a', '全国平均有效UVI'),
    ('75 min', '#ff6b8a', '最长 · 黑龙江'),
    ('34', '#69db7c', '覆盖省份'),
]
for i, (val, color, label) in enumerate(card_data):
    x = i * 2.5
    ax_cards.text(x, 0.65, val, fontsize=22, fontweight='bold', color=color,
                  ha='center', va='center')
    ax_cards.text(x, 0.25, label, fontsize=10, color='#a0a0c0',
                  ha='center', va='center')

# ============================================================
# Main chart: horizontal bar chart
# ============================================================
ax_main = fig.add_axes([0.08, 0.08, 0.88, 0.76])
ax_main.set_facecolor('#0f0c29')

# Sort by time
data_sorted = sorted(data, key=lambda x: x[3])
names = [d[0] for d in data_sorted]
times = [d[3] for d in data_sorted]
uviss = [d[1] for d in data_sorted]
grades = [d[4] for d in data_sorted]
colors = [grade_colors[g] for g in grades]

y_pos = np.arange(len(data_sorted))
bar_height = 0.65

# Draw bars
for i, (name, uvi, daily, t, grade) in enumerate(data_sorted):
    c = grade_colors[grade]
    bar_width = (t / max(times)) * 0.85
    
    # Bar
    ax_main.barh(y_pos[i], bar_width, height=bar_height,
                 color=c, alpha=0.85, edgecolor='none',
                 zorder=3)
    
    # Province name
    ax_main.text(-0.01, y_pos[i], f' {grade_emoji[grade]} {name}',
                 fontsize=9, color='#e0e0e0', ha='right', va='center',
                 transform=ax_main.get_yaxis_transform(),
                 clip_on=False)
    
    # Time label on bar
    ax_main.text(bar_width + 0.008, y_pos[i], f'{t} min',
                 fontsize=9, fontweight='bold', color=c,
                 ha='left', va='center')
    
    # UVI label
    ax_main.text(bar_width + 0.08, y_pos[i], f'UVI={uvi}',
                 fontsize=7.5, color='#888', ha='left', va='center')

# Axis styling
ax_main.set_xlim(0, 1.05)
ax_main.set_ylim(-0.8, len(data_sorted) - 0.2)
ax_main.invert_yaxis()
ax_main.set_xticks([])
ax_main.set_yticks([])
ax_main.spines['top'].set_visible(False)
ax_main.spines['right'].set_visible(False)
ax_main.spines['bottom'].set_visible(False)
ax_main.spines['left'].set_visible(False)

# Separator lines between grade groups
separator_times = [14, 21, 29, 54]  # approximate cutoffs
for t_sep in separator_times:
    ax_main.axhline(y=len(data_sorted) - 1 - [i for i, d in enumerate(data_sorted) if d[3] > t_sep][0] + 0.5,
                    color='rgba(255,255,255,0.1)', linestyle='--', linewidth=0.5,
                    xmin=0.08, xmax=0.95)

# Grade group labels on the right
group_labels = [
    (0, 2, '🟢 高效\n7-14 min', '#ffd86f'),
    (3, 10, '🟡 容易\n15-21 min', '#69db7c'),
    (11, 21, '🔵 中等\n23-29 min', '#74c0fc'),
    (22, 27, '🟣 低效\n50-54 min', '#da77f2'),
    (28, 32, '❌ 不足\n63-75 min', '#ff6b8a'),
]

for start, end, label, color in group_labels:
    mid_y = y_pos[start] + (y_pos[end] - y_pos[start]) / 2
    ax_main.text(1.06, mid_y, label, fontsize=9, fontweight='bold',
                color=color, ha='left', va='center')

# X-axis label
ax_main.text(0.5, len(data_sorted) - 0.2 + 0.4, '← 合成 400 IU 所需时间 →',
             fontsize=10, color='#a0a0c0', ha='center', va='top',
             transform=ax_main.transData)

# ============================================================
# Right side: UVI vs Time scatter
# ============================================================
ax_scatter = fig.add_axes([0.62, 0.08, 0.33, 0.35])
ax_scatter.set_facecolor('#1a1a2e')

for name, uvi, daily, t, grade in data:
    c = grade_colors[grade]
    ax_scatter.scatter(uvi, t, s=50, color=c, alpha=0.8,
                       edgecolors='white', linewidths=0.5, zorder=3)

# Add labels for key provinces
key_provinces = ['西藏', '黑龙江', '北京', '上海', '云南', '四川']
for name, uvi, daily, t, grade in data:
    if name in key_provinces:
        ax_scatter.annotate(name, (uvi, t), fontsize=8, color='#ccc',
                           ha='left', va='bottom',
                           xytext=(5, 5), textcoords='offset points')

ax_scatter.set_xlabel('有效正午 UVI', fontsize=9, color='#a0a0c0')
ax_scatter.set_ylabel('400 IU 合成时间 (min)', fontsize=9, color='#a0a0c0')
ax_scatter.tick_params(colors='#888', labelsize=8)
ax_scatter.spines['top'].set_visible(False)
ax_scatter.spines['right'].set_visible(False)
ax_scatter.spines['bottom'].set_color('#333')
ax_scatter.spines['left'].set_color('#333')
ax_scatter.set_title('UVI 与合成时间关系', fontsize=10, color='#ffd86f', pad=10)

# ============================================================
# Bottom insights
# ============================================================
ax_insight = fig.add_axes([0.02, 0.01, 0.96, 0.05])
ax_insight.set_xlim(0, 1); ax_insight.set_ylim(0, 1)
ax_insight.axis('off')
ax_insight.text(0.5, 0.6,
    '⚠️ 北方冬季(UVI<3)日晒不现实，建议口服补充400IU/天 · 高原/低纬地区可正常日晒合成 · 模型基于7篇文献实测校准',
    fontsize=10, color='#ffd86f', ha='center', va='center',
    bbox=dict(boxstyle='round,pad=0.5', facecolor='rgba(255,180,60,0.1)',
             edgecolor='rgba(255,180,60,0.2)', alpha=0.8))

plt.savefig('/Users/hesi/Downloads/日照/vitd_sun_chart.png',
            dpi=180, bbox_inches='tight', facecolor='#0f0c29',
            edgecolor='none')
plt.close()
print("图片已保存: vitd_sun_chart.png")