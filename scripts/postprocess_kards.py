# -*- coding: utf-8 -*-
"""
2039 KARDS 卡图后处理
输入：_cardart_raw/{cdir}_{category}*.png（1024x1536 AI 原画，含底部水印）
输出：client/public/assets/cards/{cdir}/l{level}_{category}_001.png × 8 等级
规则（用户 2026-09-25 拍板）：21 国 × 12 兵种 = 252 张 AI 原画，全部等级共享原画，
等级用边框色 + 稀有度光效区分（KARDS 同款）；L8 额外叠加老兵特效（焦痕/火花/刮痕）。
"""
import glob, hashlib, json, os, random
from PIL import Image, ImageDraw, ImageFilter, ImageOps

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE, "_cardart_raw")
OUT_DIR = os.path.join(BASE, "client", "public", "assets", "cards")
MANIFEST = os.path.join(BASE, "scripts", "kards_manifest.json")

CARD_W, CARD_H = 320, 480
WATERMARK_CROP = 150  # 底部裁切高度，去「AI生成 WORKBUDDY」水印

LEVEL_PALETTE = {
    1: {"border": "#6b6b6b", "glow": None},
    2: {"border": "#8a8a8a", "glow": None},
    3: {"border": "#b87333", "glow": None},
    4: {"border": "#c0c0c0", "glow": "#c0c0c0"},
    5: {"border": "#4169e1", "glow": "#4169e1"},
    6: {"border": "#9932cc", "glow": "#9932cc"},
    7: {"border": "#dc143c", "glow": "#dc143c"},
    8: {"border": "#d9a341", "glow": "#d9a341"},
}
HEX2RGB = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))


def seed_of(cid, level, category):
    h = hashlib.sha256(f"{cid}|{level}|{category}".encode()).digest()
    return int.from_bytes(h[:8], "big")


def add_glow(img, color):
    """外发光：边框色向外扩散的光晕（L4+）"""
    w, h = img.size
    glow = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    for i, alpha in ((12, 60), (9, 100), (6, 150)):
        d.rectangle([i, i, w + 24 - 1 - i, h + 24 - 1 - i], outline=color + (alpha,), width=3)
    glow = glow.filter(ImageFilter.GaussianBlur(4))
    canvas = Image.new("RGBA", glow.size, (0, 0, 0, 0))
    canvas.paste(img.convert("RGBA"), (12, 12))
    return Image.alpha_composite(canvas, glow).convert("RGB").crop((0, 0, w, h))


def veteran_effects(img, seed):
    """L8 老兵特效：焦痕 scorch / 火花 sparks / 刮痕 scratches（确定性随机）"""
    rng = random.Random(seed)
    w, h = img.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # 1. 四角焦痕（径向暗褐斑块）
    for cx, cy in ((0, 0), (w, 0), (0, h), (w, h)):
        r = rng.randint(60, 100)
        for rr, a in ((r, 46), (int(r * 0.66), 34), (int(r * 0.4), 26)):
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(20, 12, 6, a))
    # 2. 边缘暗角
    for i in range(14):
        a = 26 - i * 2
        d.rectangle([i, i, w - 1 - i, h - 1 - i], outline=(10, 8, 4, max(a, 0)))
    # 3. 火花：4-8 颗四角星爆（亮黄/白，带发光）
    for _ in range(rng.randint(4, 8)):
        sx = rng.randint(30, w - 30)
        sy = rng.randint(30, int(h * 0.55))
        size = rng.randint(6, 14)
        col = rng.choice([(255, 210, 74), (255, 243, 192)])
        halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        hd.ellipse([sx - size, sy - size, sx + size, sy + size], fill=col + (110,))
        halo = halo.filter(ImageFilter.GaussianBlur(3))
        ov = Image.alpha_composite(ov, halo)
        d = ImageDraw.Draw(ov)
        arm = size
        d.line([sx - arm, sy, sx + arm, sy], fill=col + (230,), width=1)
        d.line([sx, sy - arm, sx, sy + arm], fill=col + (230,), width=1)
        d.line([sx - arm // 2, sy - arm // 2, sx + arm // 2, sy + arm // 2], fill=col + (180,), width=1)
        d.line([sx - arm // 2, sy + arm // 2, sx + arm // 2, sy - arm // 2], fill=col + (180,), width=1)
    # 4. 战损刮痕：2-4 条细斜线
    for _ in range(rng.randint(2, 4)):
        x0 = rng.randint(-40, w // 2)
        y0 = rng.randint(0, h)
        ln = rng.randint(120, 260)
        bright = rng.choice([(255, 255, 255), (0, 0, 0)])
        d.line([x0, y0, x0 + ln, y0 + rng.randint(-60, 60)], fill=bright + (rng.randint(20, 40),), width=1)
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def process_one(raw_path, item, levels=None):
    cid, cdir, cat = item["country_id"], item["cdir"], item["category"]
    img = Image.open(raw_path).convert("RGB")
    w, h = img.size
    img = img.crop((0, 0, w, h - WATERMARK_CROP))            # 去水印
    base = ImageOps.fit(img, (CARD_W, CARD_H), method=Image.LANCZOS)

    out_dir = os.path.join(OUT_DIR, cdir)
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for level in (levels if levels else range(1, 9)):
        pal = LEVEL_PALETTE[level]
        card = base.copy()
        d = ImageDraw.Draw(card)
        bw = 6 if level >= 4 else 4
        d.rectangle([0, 0, CARD_W - 1, CARD_H - 1], outline=pal["border"], width=bw)
        if pal["glow"]:
            card = add_glow(card, HEX2RGB(pal["glow"]))
            d = ImageDraw.Draw(card)
            d.rectangle([0, 0, CARD_W - 1, CARD_H - 1], outline=pal["border"], width=bw)
        if level == 8:
            card = veteran_effects(card, seed_of(cid, level, cat))
            d = ImageDraw.Draw(card)
            d.rectangle([0, 0, CARD_W - 1, CARD_H - 1], outline=pal["border"], width=6)
        path = os.path.join(out_dir, f"l{level}_{cat}_001.png")
        card.save(path, "PNG", optimize=True)
        made.append(path)
    return made


def main(only_missing=False, levels=None):
    items = json.load(open(MANIFEST, encoding="utf-8"))
    total_files, total_cards, missing = 0, 0, []
    for item in items:
        pid = item["raw_name"]
        cands = sorted(glob.glob(os.path.join(RAW_DIR, pid + "*.png")), key=os.path.getmtime)
        if not cands:
            missing.append(pid)
            continue
        raw = cands[-1]  # 最新一张
        paths = process_one(raw, item, levels)
        total_cards += 1
        total_files += len(paths)
    lv = "全部等级" if not levels else "等级 " + ",".join(map(str, levels))
    print(f"[{lv}] 处理原画 {total_cards}/252，产出成品 {total_files} 张 → {OUT_DIR}")
    if missing:
        print(f"缺原画 {len(missing)} 张:")
        for m in missing:
            print("  -", m)
    return missing


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", default="", help="逗号分隔，如 8；留空=全部 1-8")
    args = ap.parse_args()
    lv = [int(x) for x in args.levels.split(",") if x.strip()] or None
    main(levels=lv)
