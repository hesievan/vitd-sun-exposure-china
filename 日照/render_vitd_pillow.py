#!/usr/bin/env python3
"""用 Pillow 生成中国11月维生素D合成时长可视化图片"""
from PIL import Image, ImageDraw, ImageFont
import os

# ============================================================
# Config
# ============================================================
W, H = 2400, 2000
BG_COLOR = (15, 12, 41)
CARD_BG = (26, 26, 46)
TEXT_COLOR = (224, 224, 224)
SUBTEXT_COLOR = (160, 160, 192)

grade_colors = {
    'high': (255, 216, 111),
    'easy': (105, 219, 124),
    'mid': (116, 192, 252),
    'low': (218, 119, 242),
    'very_low': (255, 107, 138),
}

# Data sorted by time
data = [
    ('西藏',   9.7, 7,  'high'),
    ('云南',   6.7, 11, 'high'),
    ('青海',   6.0, 12, 'easy'),
    ('海南',   5.5, 13, 'easy'),
    ('台湾',   5.4, 13, 'easy'),
    ('新疆南', 5.1, 14, 'easy'),
    ('新疆',   4.2, 21, 'easy'),
    ('广西',   4.6, 19, 'easy'),
    ('福建',   4.6, 20, 'easy'),
    ('广东',   4.6, 20, 'easy'),
    ('宁夏',   4.4, 21, 'easy'),
    ('甘肃',   4.4, 21, 'easy'),
    ('山西',   3.9, 23, 'mid'),
    ('陕西',   3.9, 23, 'mid'),
    ('江西',   3.8, 24, 'mid'),
    ('内蒙古', 3.8, 24, 'mid'),
    ('湖南',   3.7, 25, 'mid'),
    ('贵州',   3.6, 25, 'mid'),
    ('浙江',   3.4, 26, 'mid'),
    ('河南',   3.3, 27, 'mid'),
    ('山东',   3.2, 28, 'mid'),
    ('湖北',   3.2, 28, 'mid'),
    ('安徽',   3.1, 29, 'mid'),
    ('河北',   2.9, 50, 'low'),
    ('上海',   2.9, 50, 'low'),
    ('江苏',   2.9, 50, 'low'),
    ('天津',   2.8, 52, 'low'),
    ('北京',   2.7, 54, 'low'),
    ('辽宁',   2.7, 54, 'low'),
    ('吉林',   2.3, 63, 'very_low'),
    ('四川',   2.3, 63, 'very_low'),
    ('重庆',   2.1, 68, 'very_low'),
    ('黑龙江', 1.9, 75, 'very_low'),
]

# ============================================================
# Find font
# ============================================================
def find_font(size):
    paths = [
        '/System/Library/Fonts/PingFang.ttc',
        '/System/Library/Fonts/STHeiti Light.ttc',
        '/System/Library/Fonts/Hiragino Sans GB.ttc',
        '/Library/Fonts/Arial Unicode.ttf',
        '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except:
                continue
    return ImageFont.load_default()

font_title = find_font(56)
font_subtitle = find_font(28)
font_card_value = find_font(48)
font_card_label = find_font(20)
font_bar_name = find_font(24)
font_bar_value = find_font(22)
font_bar_uvi = find_font(18)
font_group_label = find_font(20)
font_insight = find_font(24)
font_legend = find_font(20)
font_legend_title = find_font(26)
font_section = find_font(22)

# ============================================================
# Create image
# ============================================================
img = Image.new('RGB', (W, H), BG_COLOR)
draw = ImageDraw.Draw(img)

# Gradient background
for y in range(H):
    ratio = y / H
    r = int(15 + (48 - 15) * ratio)
    g = int(12 + (43 - 12) * ratio)
    b = int(41 + (62 - 41) * ratio)
    draw.line([(0, y), (W, y)], fill=(r, g, b))

# ============================================================
# Title
# ============================================================
title_y = 60
draw.text((W // 2, title_y), '🌞 中国11月紫外线 & 维生素D合成指南',
          font=font_title, fill=grade_colors['high'], anchor='mt')
draw.text((W // 2, title_y + 70),
          '各省份正午有效紫外线指数 与 合成 400 IU 维生素D 所需日晒时长',
          font=font_subtitle, fill=SUBTEXT_COLOR, anchor='mt')
draw.text((W // 2, title_y + 110),
          '📊 基于 7 篇文献实测数据校准 · V5.1 模型',
          font=font_legend, fill=grade_colors['high'], anchor='mt')

# ============================================================
# Summary cards
# ============================================================
card_y = 200
card_h = 100
card_w = 500
card_gap = 30
total_card_w = 4 * card_w + 3 * card_gap
start_x = (W - total_card_w) // 2

cards = [
    ('7 min', grade_colors['high'], '最短 · 西藏'),
    ('3.9', (252, 157, 106), '全国平均有效UVI'),
    ('75 min', grade_colors['very_low'], '最长 · 黑龙江'),
    ('34', grade_colors['easy'], '覆盖省份'),
]

for i, (val, color, label) in enumerate(cards):
    x = start_x + i * (card_w + card_gap)
    # Card background
    draw.rounded_rectangle([x, card_y, x + card_w, card_y + card_h],
                           radius=20, fill=CARD_BG, outline=(255,255,255,30))
    draw.text((x + card_w // 2, card_y + 25), val,
              font=font_card_value, fill=color, anchor='mt')
    draw.text((x + card_w // 2, card_y + 72), label,
              font=font_card_label, fill=SUBTEXT_COLOR, anchor='mt')

# ============================================================
# Legend
# ============================================================
legend_y = 340
legend_x = 80
draw.text((legend_x, legend_y), '🎨 色彩图例', font=font_legend_title,
          fill=grade_colors['high'])

legend_items = [
    (grade_colors['high'], '🟢 高效区：UVI ≥ 5，仅需 7–14 分钟'),
    (grade_colors['easy'], '🟡 容易区：UVI 4–5，约 15–21 分钟'),
    (grade_colors['mid'], '🔵 中等区：UVI 3–4，约 23–29 分钟'),
    (grade_colors['low'], '🟣 低效区：UVI < 3，需 50+ 分钟'),
    (grade_colors['very_low'], '❌ 不足区：UVI < 2.5，日晒不现实'),
]

for i, (color, label) in enumerate(legend_items):
    y = legend_y + 35 + i * 32
    # Color dot
    draw.ellipse([legend_x, y, legend_x + 16, y + 16], fill=color)
    draw.text((legend_x + 26, y - 2), label, font=font_legend,
              fill=TEXT_COLOR)

# ============================================================
# Main bar chart
# ============================================================
bar_start_y = 570
bar_x_left = 380  # left edge for bars
bar_x_right = 1700  # right edge
bar_row_h = 38
bar_h = 26
name_x = 360  # right-align name text here

max_time = max(d[2] for d in data)

for i, (name, uvi, t, grade) in enumerate(data):
    y = bar_start_y + i * bar_row_h
    color = grade_colors[grade]
    
    # Separator line between groups
    if i > 0 and data[i-1][3] != grade:
        draw.line([(name_x - 30, y - 6), (W - 100, y - 6)],
                  fill=(255, 255, 255, 20), width=1)
    
    # Province name
    draw.text((name_x, y + 2), f' {name}', font=font_bar_name,
              fill=TEXT_COLOR, anchor='rm')
    
    # Bar background
    draw.rounded_rectangle([bar_x_left, y + 4, bar_x_right, y + bar_h + 4],
                           radius=13, fill=(255, 255, 255, 15))
    
    # Bar
    bar_w = max(50, int((t / max_time) * (bar_x_right - bar_x_left) * 0.85))
    draw.rounded_rectangle([bar_x_left, y + 4, bar_x_left + bar_w, y + bar_h + 4],
                           radius=13, fill=color)
    
    # Time label on bar
    time_str = f'{t} min'
    draw.text((bar_x_left + bar_w + 12, y + 10), time_str,
              font=font_bar_value, fill=color)
    
    # UVI label
    draw.text((bar_x_left + bar_w + 90, y + 12), f'UVI={uvi}',
              font=font_bar_uvi, fill=(136, 136, 136))

# Group labels on right side
group_labels = [
    (0, 5, '🟢 高效\n7-14 min', grade_colors['high']),
    (6, 11, '🟡 容易\n15-21 min', grade_colors['easy']),
    (12, 22, '🔵 中等\n23-29 min', grade_colors['mid']),
    (23, 28, '🟣 低效\n50-54 min', grade_colors['low']),
    (29, 33, '❌ 不足\n63-75 min', grade_colors['very_low']),
]

for start, end, label, color in group_labels:
    y_start = bar_start_y + start * bar_row_h
    y_end = bar_start_y + end * bar_row_h
    y_mid = (y_start + y_end) // 2
    lines = label.split('\n')
    for li, line in enumerate(lines):
        draw.text((W - 250, y_mid - 20 + li * 28), line,
                  font=font_group_label, fill=color)

# Arrow label
draw.text((bar_x_left + (bar_x_right - bar_x_left) // 2, bar_start_y - 30),
          '← 合成 400 IU 所需时间 →',
          font=font_section, fill=SUBTEXT_COLOR, anchor='mt')

# ============================================================
# Bottom insight box
# ============================================================
insight_y = bar_start_y + len(data) * bar_row_h + 40
insight_box_h = 120

draw.rounded_rectangle([80, insight_y, W - 80, insight_y + insight_box_h],
                        radius=20, fill=(48, 39, 99, 80), outline=grade_colors['high'])

draw.text((W // 2, insight_y + 20),
          '💡 核心发现', font=font_legend_title, fill=grade_colors['high'], anchor='mt')

insights = [
    '🏔️ 高原效应：西藏(3500m) 11月UVI达9.7，仅需7分钟',
    '☁️ 云量致命：四川盆地(晴天率25%)比同纬度浙江多花37分钟',
    '🌫️ 气溶胶：东部修正0.72，比干燥区低约30% UVI',
    '⚠️ 北方UVI<3，建议口服补充400IU/天',
]

for i, text in enumerate(insights):
    col = i % 2
    row = i // 2
    x = 140 + col * 1150
    y = insight_y + 60 + row * 30
    draw.text((x, y), text, font=font_insight, fill=TEXT_COLOR)

# ============================================================
# Footer
# ============================================================
footer_y = H - 60
draw.text((W // 2, footer_y),
          '数据来源：Wolff 2010 · Religi 2019 · Park 2019 · Kallioğlu 2024 · 毕家顺 2006 · 罗燕萍',
          font=font_legend, fill=(102, 102, 102), anchor='mt')
draw.text((W // 2, footer_y + 30),
          '⚠️ 估算值，东部不确定性±40%，西部±15%，高原±10% · 仅供参考，不构成医疗建议',
          font=font_legend, fill=(80, 80, 80), anchor='mt')

# ============================================================
# Save
# ============================================================
out_path = '/Users/hesi/Downloads/日照/vitd_sun_chart.png'
img.save(out_path, 'PNG', optimize=True)
print(f"图片已保存: {out_path}")
print(f"尺寸: {img.size[0]}x{img.size[1]}")