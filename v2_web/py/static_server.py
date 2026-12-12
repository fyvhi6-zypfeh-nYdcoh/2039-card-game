# -*- coding: utf-8 -*-
"""
Pyodide 静态模式入口
====================
在浏览器里直接跑 v2_server.py 的业务逻辑，无需 Flask / 后台进程。

对外暴露（由 JS 桥接调用）：
    handle(method, path, body_json, query_json) -> json_str
        {"status": 200, "data": {...}}
    export_state() -> json_str      导出 data 目录里的可持久化文件
    import_state(json_str) -> json_str   从 localStorage 恢复
    auto_login() -> json_str        自动登录本地全卡账号（跳过登录页）
"""

import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)                       # v2_web/py → flask shim 优先
sys.path.insert(0, os.path.dirname(_HERE))      # 项目根

import v2_server as S                            # noqa: E402

# 只读的大文件不参与持久化
_SKIP_PERSIST = {"cards_v2.json"}
LOCAL_USER = "本地玩家"


def handle(method, path, body_json="{}", query_json="{}"):
    body = json.loads(body_json or "{}") if isinstance(body_json, str) else (body_json or {})
    query = json.loads(query_json or "{}") if isinstance(query_json, str) else (query_json or {})
    try:
        res, status = S.app.handle(method, path, body, query)
    except Exception as e:                       # 兜底：把异常回传给前端便于排查
        import traceback
        return json.dumps({"status": 500,
                           "data": {"ok": False, "msg": f"{type(e).__name__}: {e}",
                                    "trace": traceback.format_exc()[-1200:]}},
                          ensure_ascii=False)
    return json.dumps({"status": status, "data": res}, ensure_ascii=False)


def export_state():
    """把 data 目录下的存档类 JSON 打包返回，供 localStorage 持久化"""
    out = {}
    data_dir = S.DATA
    try:
        names = sorted(os.listdir(data_dir))
    except Exception:
        names = []
    for name in names:
        if not name.endswith(".json") or name in _SKIP_PERSIST:
            continue
        try:
            with open(os.path.join(data_dir, name), encoding="utf-8") as f:
                out[name] = f.read()
        except Exception:
            continue
    return json.dumps(out, ensure_ascii=False)


def import_state(state_json):
    """启动时从 localStorage 恢复存档"""
    try:
        st = json.loads(state_json or "{}")
    except Exception:
        return json.dumps({"ok": False, "msg": "state 解析失败"})
    n = 0
    for name, content in st.items():
        if "/" in name or "\\" in name or not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(S.DATA, name), "w", encoding="utf-8") as f:
                f.write(content)
            n += 1
        except Exception:
            continue
    return json.dumps({"ok": True, "files": n})


def auto_login():
    """本地账号：首次创建全卡档案并直接登录，避免静态站卡在登录页"""
    acc = S._load_accounts()
    if LOCAL_USER not in acc:
        salt = "local"
        acc[LOCAL_USER] = {"salt": salt, "hash": S._hash("2039", salt),
                           "created": time.strftime("%Y-%m-%d %H:%M:%S")}
        S._save_accounts(acc)
        prof = S.load_profile_of(LOCAL_USER)
        prof.user = LOCAL_USER
        S.grant_all_cards(prof, currency=10000)
        prof.newbie = {"step": 3, "progress": 0, "done": True,
                       "claimed": "（本地全卡）"}
        S.save_profile_of(LOCAL_USER, prof)
    S.SESSION["user"] = LOCAL_USER
    S.PROFILE = S.load_profile_of(LOCAL_USER)
    S.PROFILE.user = LOCAL_USER
    return json.dumps({"ok": True, "user": LOCAL_USER,
                       "currency": S.PROFILE.currency,
                       "cards": len(S.PROFILE.collection)}, ensure_ascii=False)
