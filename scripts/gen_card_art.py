# -*- coding: utf-8 -*-
"""
M4-E 真卡图生成脚本（L1-L7 PIL 程序化）
────────────────────────────────────────
生成 21 国 × 12 兵种 × L1-L7 = 1764 张卡图。
- 命名：{country_dir}/l{level}_{category}_001.png（每国每兵种每级 1 张）
- 规格：320×480 PNG，≤400KB
- L8 由豆包 AI 生成（见 gen_doubao_l8.py / process_doubao_l8.py）
- 输出到 client/public/assets/cards/（Vite 直接静态托管）
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
sys.path.insert(0, WS)

from game.db.countries import COUNTRIES_21, CATEGORIES, CATEGORY_NAMES

OUTPUT_DIR = os.path.join(WS, 'client', 'public', 'assets', 'cards')

# ── 12 兵种图标（emoji）────────────────────────────
CATEGORY_ICONS = {
    'infantry':    '🪖',
    'light_tank':  '🚙',
    'medium_tank': '🚗',
    'heavy_tank':  '🚛',
    'missile':     '🚀',
    'submarine':   '🚢',
    'carrier':     '⛴️',
    'battleship':  '🛳️',
    'aa_gun':      '🎯',
    'at_gun':      '💥',
    'fighter':     '✈️',
    'bomber':      '🛩️',
}

# ── 8 档配色（L8 仅供豆包金卡参考，PIL 只生成 L1-L7）────
LEVEL_PALETTE = {
    1: {'border': '#6b6b6b', 'bg': '#2a2a2a', 'text': '#cccccc', 'glow': None},
    2: {'border': '#8a8a8a', 'bg': '#2c2c2c', 'text': '#dddddd', 'glow': None},
    3: {'border': '#b87333', 'bg': '#2e2620', 'text': '#e8c89b', 'glow': None},
    4: {'border': '#c0c0c0', 'bg': '#2c2c30', 'text': '#ffffff', 'glow': '#c0c0c0'},
    5: {'border': '#4169e1', 'bg': '#1c1c30', 'text': '#b0c4ff', 'glow': '#4169e1'},
    6: {'border': '#9932cc', 'bg': '#2a1a30', 'text': '#d8b0ff', 'glow': '#9932cc'},
    7: {'border': '#dc143c', 'bg': '#2a1a1a', 'text': '#ff8090', 'glow': '#dc143c'},
    8: {'border': '#d9a341', 'bg': '#2a2010', 'text': '#ffeb99', 'glow': '#d9a341'},
}

CARD_W, CARD_H = 320, 480
ICON_SIZE = 130

_font_cache = {}


def _emoji_font(size: int):
    """彩色 emoji 字体（兵种图标用）"""
    return _font_for('emoji', size)


def _cn_font(size: int):
    """中文字体（兵种名/国家名用，微软雅黑）"""
    return _font_for('cn', size)


def _font_for(kind: str, size: int):
    key = (kind, size)
    if key in _font_cache:
        return _font_cache[key]
    windir = os.environ.get('WINDIR', r'C:\Windows')
    if kind == 'emoji':
        candidates = ['seguiemj.ttf', 'seguisym.ttf']
    else:
        candidates = ['msyh.ttc', 'msyhbd.ttc', 'simhei.ttf', 'simsun.ttc', 'arial.ttf']
    for f in candidates:
        p = os.path.join(windir, 'Fonts', f)
        if os.path.exists(p):
            try:
                idx = 0 if f.endswith('.ttc') else None
                kw = {'index': idx} if idx is not None else {}
                _font_cache[key] = ImageFont.truetype(p, size, **kw)
                return _font_cache[key]
            except Exception:
                continue
    _font_cache[key] = ImageFont.load_default()
    return _font_cache[key]


def make_card_image(country_id: int, country_name: str, country_dir: str,
                    level: int, category: str) -> Image.Image:
    """生成单张卡图（320×480）"""
    palette = LEVEL_PALETTE[level]
    icon = CATEGORY_ICONS[category]

    img = Image.new('RGB', (CARD_W, CARD_H), palette['bg'])
    draw = ImageDraw.Draw(img)

    # 1. 外边框
    border_w = 4 if level <= 4 else 6
    for offset in range(border_w):
        draw.rectangle(
            [offset, offset, CARD_W - 1 - offset, CARD_H - 1 - offset],
            outline=palette['border'])

    # 2. 内框（深底）
    draw.rectangle(
        [border_w + 4, border_w + 4, CARD_W - border_w - 5, CARD_H - border_w - 5],
        fill='#151515')

    # 3. 兵种图标（emoji 大图，居中）
    icon_x = (CARD_W - ICON_SIZE) // 2
    icon_y = 100
    draw.text((icon_x, icon_y), icon, font=_emoji_font(ICON_SIZE), fill=palette['text'])

    # 4. 等级标记（左上）
    draw.text((12, 10), f'L{level}', font=_cn_font(34), fill=palette['border'])

    # 5. 兵种编号（右上，12 兵种序号）
    cat_idx = CATEGORIES.index(category) + 1
    draw.text((CARD_W - 60, 14), f'#{cat_idx:03d}', font=_cn_font(18), fill=palette['text'])

    # 6. 兵种名（底部，中文）
    cat_cn = CATEGORY_NAMES[category]
    draw.text((16, CARD_H - 70), cat_cn, font=_cn_font(26), fill=palette['text'])

    # 7. 国家名（小字底部）
    draw.text((16, CARD_H - 40), country_name, font=_cn_font(16), fill=palette['text'])

    # 8. 稀有度光效（L4+ 发光边）
    if palette['glow']:
        glow = palette['glow']
        for r in range(1, 4):
            off = border_w + r
            draw.rectangle(
                [off, off, CARD_W - 1 - off, CARD_H - 1 - off],
                outline=glow)

    return img


def gen_l1_l7():
    """生成 21 国 × 12 兵种 × L1-L7 = 1764 张"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    count = 0
    for cid, cname, cdir, _align, _main, _vassal in COUNTRIES_21:
        cdir_path = os.path.join(OUTPUT_DIR, cdir)
        os.makedirs(cdir_path, exist_ok=True)
        for level in range(1, 8):  # 只生成 L1-L7
            for cat in CATEGORIES:
                img = make_card_image(cid, cname, cdir, level, cat)
                path = os.path.join(cdir_path, f'l{level}_{cat}_001.png')
                img.save(path, 'PNG', optimize=True)
                count += 1
    print(f'[OK] L1-L7 生成 {count} 张 → {OUTPUT_DIR}')


if __name__ == '__main__':
    gen_l1_l7()
