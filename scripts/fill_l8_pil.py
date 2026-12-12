# -*- coding: utf-8 -*-
"""
补齐缺失的 L8 金卡（PIL 程序化金卡兜底）
────────────────────────────────────────
遍历 21 国 × 12 兵种，若 l8_{cat}_001.png 不存在，则用金色配色生成占位金卡。
已有的 AI 豆包金卡（如 baqian 全 12 张）不会被覆盖。

用法：
    python scripts/fill_l8_pil.py
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
sys.path.insert(0, WS)

from game.db.countries import COUNTRIES_21, CATEGORIES
from scripts.gen_card_art import make_card_image, OUTPUT_DIR


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filled = 0
    skipped = 0
    for cid, cname, cdir, _align, _main, _vassal in COUNTRIES_21:
        cdir_path = os.path.join(OUTPUT_DIR, cdir)
        os.makedirs(cdir_path, exist_ok=True)
        for cat in CATEGORIES:
            path = os.path.join(cdir_path, f'l8_{cat}_001.png')
            if os.path.exists(path):
                skipped += 1
                continue
            img = make_card_image(cid, cname, cdir, level=8, category=cat)
            img.save(path, 'PNG', optimize=True)
            filled += 1
    print(f'[OK] 补齐 L8 金卡 {filled} 张，跳过已存在 {skipped} 张')


if __name__ == '__main__':
    main()
