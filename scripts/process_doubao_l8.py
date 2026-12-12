# -*- coding: utf-8 -*-
"""
M4-E 豆包 L8 金卡后处理脚本
────────────────────────────
豆包批量下载的 ZIP → 统一裁切 320×480 + 加金边 → 落到 client/public/assets/cards/{dir}/l8_{cat}_001.png

用法：
    python scripts/process_doubao_l8.py <zip_path>

命名约定（与 M4_E_豆包L8提示词.csv 的 filename 字段一致）：
    {country_dir}/l8_{category}_001.png
"""
import os, sys, zipfile, shutil
from PIL import Image, ImageDraw, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
sys.path.insert(0, WS)

from game.db.countries import COUNTRY_DIR, CATEGORIES

CARD_W, CARD_H = 320, 480
GOLD = '#d9a341'

# 豆包 ZIP 内文件名 → (country_dir, category) 的解析
# 豆包导出通常按提交顺序命名（如 00001.png ... 00252.png），
# 需要依赖与 CSV 相同顺序的映射。若 ZIP 内文件名自带 country/category 则优先。
def _order_map():
    """CSV 顺序 → (country_dir, category)。豆包按提交顺序返回图片。"""
    import csv
    csv_path = r'C:\Users\xiaob\Desktop\M4AE\M4_E_豆包L8提示词.csv'
    order = []
    with open(csv_path, encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            cdir = row['filename'].split('/')[0]
            order.append((cdir, row['category']))
    return order


def process_doubao_zip(zip_path: str, output_dir: str = None):
    """处理豆包 ZIP：裁切 + 金边 + 落地"""
    if output_dir is None:
        output_dir = os.path.join(WS, 'client', 'public', 'assets', 'cards')
    os.makedirs(output_dir, exist_ok=True)

    order = _order_map()
    assert len(order) == 252, f'CSV 应 252 条，实得 {len(order)}'

    with zipfile.ZipFile(zip_path) as z:
        pngs = sorted([n for n in z.namelist()
                       if n.lower().endswith(('.png', '.jpg', '.jpeg'))])
        print(f'[info] ZIP 内图片 {len(pngs)} 张，CSV 映射 {len(order)} 条')

        # 若 ZIP 文件名本身带国家目录（形如 baqian/l8_xxx.png），按文件名解析
        by_name = {}
        for n in pngs:
            base = os.path.basename(n)
            by_name[base] = n

        written = 0
        for i, (cdir, cat) in enumerate(order):
            # 尝试 1：按 CSV filename 精确匹配（豆包保留了原文件名时）
            target_name = f'l8_{cat}_001.png'
            src_name = by_name.get(target_name)
            # 尝试 2：按顺序匹配（豆包按序号导出 00001.png...）
            if src_name is None:
                seq = f'{i + 1:05d}'
                for cand in by_name.values():
                    if seq in cand:
                        src_name = cand
                        break
            if src_name is None:
                print(f'[warn] 未匹配到第 {i + 1} 张（{cdir}/{cat}），跳过')
                continue

            with z.open(src_name) as fp:
                img = Image.open(fp).convert('RGB')
            img = ImageOps.fit(img, (CARD_W, CARD_H), method=Image.LANCZOS)
            draw = ImageDraw.Draw(img)
            draw.rectangle([0, 0, CARD_W - 1, CARD_H - 1], outline=GOLD, width=6)

            out_path = os.path.join(output_dir, cdir, target_name)
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            img.save(out_path, 'PNG', optimize=True)
            written += 1

    print(f'[OK] 豆包 L8 处理 {written} 张 → {output_dir}')
    return written


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    process_doubao_zip(sys.argv[1])
