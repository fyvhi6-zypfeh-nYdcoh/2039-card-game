"""
generate_placeholders.py — 用 Pillow 生成白迁卡图占位图
生成 L1-L8 × 12兵种 = 96 张卡图，保存到 m1_demo/static/
"""

import os
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("❌ 需要 Pillow，运行: pip install pillow")
    sys.exit(1)

# 路径
SCRIPT_DIR = Path(__file__).parent.resolve()
STATIC_DIR = SCRIPT_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)

# 尺寸
W, H = 192, 272

# 颜色
BG        = (31,  31,  35)   # #1f1f23
ACCENT    = (77, 140, 217)   # #4D8CD9  covenant 蓝
GOLD      = (217, 163, 65)   # #D9A341  金色
TEXT      = (232, 224, 200)  # #E8E0C8  米白
HP_RED    = (199,  56,  56)  # #C73838
ATK_GOLD  = (232, 153,  64)  # #E89940
WHITE     = (255, 255, 255)
DARK_GRAY = (60,  60,  68)


def _font(size: int) -> ImageFont.FreeTypeFont:
    """加载系统字体，fallback 到默认"""
    font_paths = [
        "C:/Windows/Fonts/msyh.ttc",   # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/arial.ttf",
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def generate_card(
    card_id: str,
    name: str,
    atk: int,
    hp: int,
    tech_level: int,
    rarity: str,
    cost: int = 3,
) -> Image.Image:
    """生成单张占位卡图"""
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # 顶部 6px 色条（阵营蓝）
    draw.rectangle([(0, 0), (W - 1, 5)], fill=ACCENT)

    # 右上角品质角标（1px 小三角，非必须）
    # 左上角费用圆
    cx, cy = 22, 22
    r = 16
    draw.ellipse([(cx - r, cy - r), (cx + r, cy + r)], fill=GOLD)
    font_cost = _font(14)
    draw.text(
        (cx - 5, cy - 9),
        str(cost),
        fill=WHITE,
        font=font_cost,
    )

    # 中部卡名
    font_name = _font(11)
    # 名字最多 8 字
    display_name = name if len(name) <= 8 else name[:7] + "…"
    # 计算居中
    bbox = draw.textbbox((0, 0), display_name, font=font_name)
    name_w = bbox[2] - bbox[0]
    draw.text(
        ((W - name_w) // 2, H // 2 - 20),
        display_name,
        fill=TEXT,
        font=font_name,
    )

    # 左下 ATK
    font_stat = _font(13)
    draw.text((6, H - 30), str(atk), fill=ATK_GOLD, font=font_stat)
    # 右下 HP
    draw.text((W - 28, H - 30), str(hp), fill=HP_RED, font=font_stat)

    # 底部科技等级标签
    bar_y = H - 10
    draw.rectangle([(0, bar_y), (W - 1, H - 1)], fill=ACCENT)
    label = f"L{tech_level}"
    font_lvl = _font(9)
    bbox = draw.textbbox((0, 0), label, font=font_lvl)
    lw = bbox[2] - bbox[0]
    draw.text(((W - lw) // 2, bar_y + 1), label, fill=WHITE, font=font_lvl)

    # 卡片 ID 文字（调试用，小字）
    font_id = _font(7)
    draw.text((4, 38), card_id[-12:], fill=DARK_GRAY, font=font_id)

    return img


# ─── 兵种 & 名字模板 ──────────────────────────────────────────────────────

CATEGORIES = [
    ("infantry",    "步兵"),
    ("light_tank",  "轻型坦克"),
    ("medium_tank", "中型坦克"),
    ("heavy_tank",  "重型坦克"),
    ("fighter",     "战斗机"),
    ("bomber",      "轰炸机"),
    ("submarine",   "潜艇"),
    ("carrier",     "航母"),
    ("missile",     "导弹"),
    ("aa_gun",      "防空炮"),
    ("at_gun",      "反坦克炮"),
    ("battleship",  "战列舰"),
]

RARITY_NAMES = {
    "common":    "普通",
    "uncommon":  "稀有",
    "rare":      "卓越",
    "epic":      "史诗",
    "legendary": "传说",
}


def main():
    import random
    rng = random.Random(42)

    count = 0
    for tier in range(1, 9):          # L1 ~ L8
        for idx, (cat, cat_name) in enumerate(CATEGORIES):
            counter = idx + 1
            card_id = f"baqian_l{tier}_{cat}_{counter:03d}"
            atk = tier * 12
            hp  = tier * 8

            rarity = rng.choices(
                ["common", "uncommon", "rare", "epic", "legendary"],
                weights=[50, 30, 15, 4, 1],
                k=1,
            )[0]
            rarity_name = RARITY_NAMES[rarity]
            name = f"{cat_name}{rarity_name}-{tier}级"

            # 费用 = tier，简化
            cost = min(tier + 1, 10)

            img = generate_card(card_id, name, atk, hp, tier, rarity, cost)
            out_path = STATIC_DIR / f"placeholder_{card_id}.png"
            img.save(out_path)
            count += 1

    print(f"✅ 生成了 {count} 张占位图 → static/")


if __name__ == "__main__":
    main()
