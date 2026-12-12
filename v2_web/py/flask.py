# -*- coding: utf-8 -*-
"""
浏览器端极简 Flask 兼容层（Pyodide 静态模式）
================================================
目的：让 `v2_server.py` 几乎不改一行就能在 Pyodide 里运行。

只实现 v2_server.py 实际用到的接口：
    Flask / route / get / post
    request.args / request.get_json / request.method
    jsonify / send_from_directory / Response

路由匹配顺序：具体路由优先，`<path:...>` 通配放最后，
避免 `/<path:p>` 把 `/api/*` 全部吞掉。
"""

import inspect
import re as _re


class _Args(dict):
    """request.args：支持 .get(key, default)，值均为字符串"""

    def get(self, key, default=None):
        v = dict.get(self, key, None)
        return default if v is None else v


class _Request:
    def __init__(self):
        self.args = _Args()
        self.method = "GET"
        self.path = "/"
        self._body = {}

    def get_json(self, force=False, silent=False):
        return self._body


request = _Request()


class Response:
    def __init__(self, body="", status=200, mimetype=None, headers=None):
        self.body = body
        self.status = status
        self.mimetype = mimetype
        self.headers = headers or {}


def jsonify(obj=None, **kwargs):
    """返回 Python 对象本身，由 JS 桥接层统一 JSON 序列化"""
    if obj is None:
        obj = kwargs
    return obj


def send_from_directory(directory, path, **kwargs):
    """静态文件在浏览器里由页面直接加载，这里只做占位"""
    return {"__static__": True, "directory": directory, "path": path}


class Flask:
    def __init__(self, import_name, static_folder=None, **kwargs):
        self.import_name = import_name
        self.routes = []          # [(METHOD, rule, fn)]

    def route(self, rule, **opts):
        methods = opts.get("methods") or ["GET"]

        def deco(fn):
            for m in methods:
                self.routes.append((m.upper(), rule, fn))
            return fn

        return deco

    def get(self, rule, **opts):
        opts["methods"] = ["GET"]
        return self.route(rule, **opts)

    def post(self, rule, **opts):
        opts["methods"] = ["POST"]
        return self.route(rule, **opts)

    def run(self, *args, **kwargs):
        return None

    # ---------------------------------------------------------- 分发
    def handle(self, method, path, body=None, query=None):
        request.method = (method or "GET").upper()
        request.path = path
        request._body = body or {}
        request.args = _Args(query or {})

        cands = [(m, r, f) for (m, r, f) in self.routes
                 if m == request.method]
        # 具体路由优先，`<path:...>` 通配最后
        ordered = ([c for c in cands if "<path:" not in c[1]]
                   + [c for c in cands if "<path:" in c[1]])

        for _, rule, fn in ordered:
            params = _match(rule, path)
            if params is None:
                continue
            sig = inspect.signature(fn)
            if not set(params).issubset(sig.parameters):
                continue
            res = fn(**params)
            status = 200
            if isinstance(res, tuple):
                res, status = res[0], res[1]
            if isinstance(res, dict) and res.get("__static__"):
                return {"ok": False, "msg": "static file handled by page"}, 404
            return res, status
        return {"ok": False, "msg": f"404 {path}"}, 404


def _match(rule, path):
    """规则匹配：精确优先，其次把 <name> / <path:name> 当模板变量"""
    if rule == path:
        return {}
    parts, keys = [], []
    for seg in rule.split("/"):
        if seg.startswith("<") and seg.endswith(">"):
            name = seg[1:-1]
            if ":" in name:
                _, name = name.split(":", 1)
                parts.append("(.+)")
            else:
                parts.append("([^/]+)")
            keys.append(name)
        else:
            parts.append(_re.escape(seg))
    pattern = "^" + "/".join(parts) + "$"
    m = _re.match(pattern, path)
    if not m:
        return None
    return dict(zip(keys, m.groups()))
