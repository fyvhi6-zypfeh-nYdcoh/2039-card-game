# -*- coding: utf-8 -*-
"""
M4-E 豆包 L8 金卡全自动批量生成
────────────────────────────────
读 M4_E_豆包L8提示词.csv（252 条）→ 调火山方舟 Seedream API 文生图
→ 下载 → 直接落到 client/public/assets/cards/{dir}/l8_{cat}_001.png

用法：
    python scripts/gen_doubao_l8.py --api-key <ARK_API_KEY> [--start 0] [--limit 10]

环境变量方式（推荐，避免 key 进命令行历史）：
    $env:ARK_API_KEY="your-key"
    python scripts/gen_doubao_l8.py [--start 0] [--limit 10]

说明：
- 默认单张串行生成，避免限流（IPM 500 张/分钟，但建议保守）
- --start/--limit 支持断点续传（中途失败后从断点继续）
- 已存在的图会跳过（幂等），除非加 --force
"""
import os, sys, csv, time, argparse, json

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
sys.path.insert(0, WS)

# 火山方舟 Seedream 文生图接口
API_URL = 'https://ark.cn-beijing.volces.com/api/v3/images/generations'
# 模型 ID（Seedream 5.0 lite，支持文生图 + 组图）
MODEL = 'doubao-seedream-5-0-lite-260128'
# 备用模型（更便宜）
MODEL_ALT = 'doubao-seedream-4-0-250828'

CSV_PATH = r'C:\Users\xiaob\Desktop\M4AE\M4_E_豆包L8提示词.csv'
OUT_DIR = os.path.join(WS, 'client', 'public', 'assets', 'cards')


def load_rows():
    with open(CSV_PATH, encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def gen_image(api_key, prompt, model=MODEL, size='2K'):
    """调用文生图接口，返回图片 URL"""
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}',
    }
    payload = {
        'model': model,
        'prompt': prompt,
        'size': size,
        'output_format': 'png',
        'watermark': False,
        'response_format': 'url',
    }
    r = requests.post(API_URL, headers=headers, json=payload, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f'API {r.status_code}: {r.text[:300]}')
    data = r.json()
    # Seedream 返回结构：data[0].url
    try:
        url = data['data'][0]['url']
    except (KeyError, IndexError, TypeError):
        raise RuntimeError(f'响应无 url: {json.dumps(data, ensure_ascii=False)[:300]}')
    return url


def download(url, out_path):
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'wb') as f:
        f.write(r.content)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--api-key', default=None, help='ARK API Key（也可用环境变量 ARK_API_KEY）')
    ap.add_argument('--start', type=int, default=0, help='从第 N 条开始（断点续传）')
    ap.add_argument('--limit', type=int, default=0, help='最多生成 N 条（0=全部）')
    ap.add_argument('--model', default=MODEL, help='模型 ID')
    ap.add_argument('--size', default='2K', help='尺寸：2K/4K/1024x1024 等')
    ap.add_argument('--force', action='store_true', help='覆盖已存在文件')
    ap.add_argument('--sleep', type=float, default=0.5, help='每张间隔秒数（限流保护）')
    args = ap.parse_args()

    api_key = args.api_key or os.environ.get('ARK_API_KEY')
    if not api_key:
        print('[错误] 缺少 API Key。用 --api-key 或环境变量 ARK_API_KEY 提供')
        sys.exit(1)

    rows = load_rows()
    total = len(rows)
    end = min(total, args.start + args.limit) if args.limit else total

    ok, fail, skip = 0, 0, 0
    for i in range(args.start, end):
        row = rows[i]
        fname = row['filename']          # 如 baqian/l8_infantry_001.png
        out_path = os.path.join(OUT_DIR, fname)

        if os.path.exists(out_path) and not args.force:
            skip += 1
            print(f'[{i+1}/{total}] skip 已存在 {fname}')
            continue

        try:
            url = gen_image(api_key, row['prompt'], model=args.model, size=args.size)
            download(url, out_path)
            ok += 1
            print(f'[{i+1}/{total}] OK   {fname}')
        except Exception as e:
            fail += 1
            print(f'[{i+1}/{total}] FAIL {fname}: {e}')

        time.sleep(args.sleep)

    print(f'\n完成：成功 {ok} / 失败 {fail} / 跳过 {skip} / 共 {end - args.start}')


if __name__ == '__main__':
    main()
