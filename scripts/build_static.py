# -*- coding: utf-8 -*-
"""
生成静态版引擎包 v2_web/engine_bundle.js
=========================================
把 Python 引擎源码 + 卡池 + Flask 垫片打包成 JS 全局变量，
这样双击 index_static.html（file:// 协议）也能运行，不需要 fetch 本地文件。

用法： py -3.12 scripts/build_static.py
"""

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

FILES = [
    "game/__init__.py",
    "game/core/__init__.py",
    "game/core/rules.py",
    "game/core/countries.py",
    "game/core/cardclass.py",
    "game/core/vanilla.py",
    "game/core/cardpool.py",
    "game/core/effects.py",
    "game/core/battle.py",
    "game/core/ai.py",
    "game/core/deck.py",
    "game/core/progression.py",
    "game/core/newbie.py",
    "v2_server.py",
    "v2_web/py/flask.py",
    "v2_web/py/static_server.py",
    "data/cards_v2.json",
]


def main():
    bundle = {}
    for rel in FILES:
        path = os.path.join(ROOT, rel)
        with open(path, encoding="utf-8") as f:
            bundle[rel] = f.read()
    payload = "window.ENGINE_BUNDLE=" + json.dumps(
        bundle, ensure_ascii=False, separators=(",", ":")) + ";"
    out = os.path.join(ROOT, "v2_web", "engine_bundle.js")
    with open(out, "w", encoding="utf-8") as f:
        f.write(payload)
    size = os.path.getsize(out)
    print(f"写入 {out}")
    print(f"文件数 {len(bundle)}，体积 {size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
