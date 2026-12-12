# -*- coding: utf-8 -*-
"""
_flask_stub.py — 极简 Flask 替身，仅用于在「无 Flask 环境」下跑 mock_main_station 的
route 逻辑 + 真实 SQLite 持久化。生产运行仍用真实 Flask。

支持 mock_main_station.py 实际用到的能力：
  - Flask(__name__).route(...).app_context().test_client().run()
  - request.get_json() / request.headers
  - jsonify(...) 以及 return jsonify(...), status 元组形式
  - @wraps 装饰器（来自 functools）
  - g 对象（request 级变量容器）
"""

from functools import wraps as _wraps
import sqlite3 as _sqlite3


class _Request:
    """模块级单例，由 Client 在每次请求前填充。"""
    def __init__(self):
        self._json = {}
        self._headers = {}
        self._args = {}

    def get_json(self, silent=False):
        return self._json

    def get_data(self, *a, **k):
        return str(self._json)

    @property
    def headers(self):
        # 兼容 dict-like 取值；同时支持 .get
        class _H(dict):
            pass
        h = _H(self._headers)
        h.get = lambda k, d=None: self._headers.get(k, d)
        return h

    @property
    def args(self):
        return self._args


class _G:
    def __init__(self):
        self._keys = set()

    def __contains__(self, key):
        return key in self._keys

    def __setitem__(self, key, val):
        self._keys.add(key)
        setattr(self, key, val)

    def __getitem__(self, key):
        return getattr(self, key)

    def pop(self, key, default=None):
        self._keys.discard(key)
        return getattr(self, key, default)

    def get(self, key, default=None):
        return getattr(self, key, default)


# 模块级 request / g 单例
request = _Request()
g = _G()


class Response:
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code

    def get_json(self, silent=False):
        return self._data


class _Client:
    def __init__(self, routes):
        self._routes = routes          # {(method, path): handler}

    def _call(self, method, path, json=None, headers=None):
        request._json = json or {}
        request._headers = dict(headers or {})
        request._args = {}
        handler = self._routes.get((method, path))
        if handler is None:
            return Response({"error": "not found"}, 404)
        out = handler()
        # 支持 return jsonify(...), status 元组
        if isinstance(out, tuple):
            body, status = out
            if hasattr(body, "_data"):
                return Response(body._data, status)
            return Response(body, status)
        return out

    def get(self, path, **kw):
        return self._call("GET", path, headers=kw.get("headers"))

    def post(self, path, **kw):
        return self._call("POST", path, json=kw.get("json"), headers=kw.get("headers"))


class Flask:
    def __init__(self, name):
        self.name = name
        self.config = {}
        self._routes = {}

    def route(self, path, methods=None):
        methods = methods or ["GET"]
        def deco(fn):
            for m in methods:
                self._routes[(m, path)] = fn
            return fn
        return deco

    def teardown_appcontext(self, fn):
        # 替身：仅注册，不执行
        return fn

    def app_context(self):
        from contextlib import contextmanager
        @contextmanager
        def _ctx():
            yield
        return _ctx()

    def test_client(self):
        return _Client(self._routes)

    def run(self, *a, **k):
        pass


def jsonify(data):
    return Response(data, 200)


def wraps(fn):
    return _wraps(fn)
