# -*- coding: utf-8 -*-
"""
L8 老兵卡 批量生图 - OpenAI 兼容聚合通道 (ofox / API-Models / 官方方舟)
=====================================================================
- 一次一张：卡内美术图（金边由前端卡框负责）
- 直接出 320x480 竖图(2:3)
- 断点续传：doubao_progress.json 记已完成，重跑自动跳过
- 限频退避 + 硬错停跑保进度

用法(任选通道，默认 ofox)：
  set DOUBAO_API_KEY=你的Key
  python doubao_batch_gen.py

通道切换(环境变量 DOUBAO_BASE / DOUBAO_MODEL)：
  ofox(默认)     https://api.ofox.io/v1       volcengine/doubao-seedream-5.0-lite   $0.035/张
  API-Models     https://api.apimodels.app/v1  doubao-seedream-5-0-260128            $0.055/张
  方舟官方       https://ark.cn-beijing.volces.com/api/v3  doubao-seedream-5-0-260128   ¥0.22/张

输出：client/public/assets/cards/<国家>/l8_xxx.png
"""
import os
import csv
import json
import time
import base64

import requests

# ---------- 配置 ----------
API_URL = os.environ.get(
    "DOUBAO_BASE", "https://api.ofox.io/v1/images/generations"
)
MODEL = os.environ.get(
    "DOUBAO_MODEL", "volcengine/doubao-seedream-5.0-lite"
)
API_KEY = os.environ.get("DOUBAO_API_KEY", "")

CSV_PATH = os.environ.get(
    "DOUBAO_CSV",
    r"C:\Users\xiaob\Desktop\M4AE\M4_E_豆包L8提示词_老兵_v4.csv",
)
# 输出：卡内美术图（不给 AI 加金边），落 cards/<国家>/l8_xxx.png
OUT_ROOT = os.environ.get(
    "DOUBAO_OUT",
    r"C:\Users\xiaob\.qclaw\workspace-tfxjjhfnjialcuju\client\public\assets\cards",
)
PROGRESS = os.path.join(os.path.dirname(CSV_PATH), "doubao_progress.json")

MAX_RETRY = 8
# 直出竖图 320x480（2:3）—— ofox 支持自定义 宽x高；若报错改 "2:3"
SIZE = os.environ.get("DOUBAO_SIZE", "320x480")


def load_progress():
    if os.path.exists(PROGRESS):
        with open(PROGRESS, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_progress(p):
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=2)


def generate_one(prompt, attempt=0):
    if not API_KEY:
        raise RuntimeError("DOUBAO_API_KEY 未设置")
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": MODEL,
        "prompt": prompt,
        "size": SIZE,
        "n": 1,
        "response_format": "url",
    }
    try:
        r = requests.post(API_URL, headers=headers, json=body, timeout=300)
    except requests.exceptions.RequestException:
        if attempt < MAX_RETRY:
            time.sleep(min(2 ** attempt * 5, 60))
            return generate_one(prompt, attempt + 1)
        raise

    if r.status_code == 429:
        wait = min(2 ** attempt * 30, 300)
        print(f"    [限频] 等 {wait}s 重试 ...")
        time.sleep(wait)
        return generate_one(prompt, attempt + 1)

    if r.status_code != 200:
        raise RuntimeError(f"API {r.status_code}: {r.text[:400]}")

    data = r.json()
    item = data["data"][0]
    if "url" in item:
        return requests.get(item["url"], timeout=300).content
    if "b64_json" in item:
        return base64.b64decode(item["b64_json"])
    raise RuntimeError(f"未知返回: {str(data)[:200]}")


def main():
    prog = load_progress()
    with open(CSV_PATH, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    print(f"通道 {API_URL} | 模型 {MODEL} | 共 {len(rows)} | 已完成 {len(prog)} | 待跑 {len(rows)-len(prog)}")

    done = 0
    for i, row in enumerate(rows):
        fn = row["filename"]
        if fn in prog:
            continue
        print(f"[{i+1}/{len(rows)}] {fn}")
        try:
            content = generate_one(row["prompt"])
            out = os.path.join(OUT_ROOT, fn)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fp:
                fp.write(content)
            prog[fn] = "ok"
            done += 1
            save_progress(prog)
        except RuntimeError as e:
            save_progress(prog)
            print(f"    [停] {e}\n    进度已存，修复后重跑续传。")
            break
        except Exception as e:
            save_progress(prog)
            print(f"    [意外] {e}\n    进度已存。")
            break

    print(f"本轮新增 {done} | 累计 {len(prog)}/{len(rows)}")


if __name__ == "__main__":
    main()
