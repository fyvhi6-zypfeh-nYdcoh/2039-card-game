/* ==========================================================================
   2039 · 静态模式桥接（Pyodide）
   把 Python 引擎跑进浏览器，前端 API 调用不再依赖后台服务端。
   加载顺序：engine_bundle.js → pybridge.js → app.js
   ========================================================================== */
(function () {
  // 本地运行时（随项目一起部署，无需外网；file:// 下请用本地静态服务器打开）
  const PYODIDE_URL = './pyodide/';
  const PY_ROOT = '/home/pyodide';
  const STATE_KEY = '2039_state';
  let py = null;
  let saveTimer = null;

  function ui(text, pct) {
    const box = document.getElementById('pyLoading');
    const msg = document.getElementById('pyLoadingMsg');
    const bar = document.getElementById('pyLoadingBar');
    if (msg) msg.textContent = text;
    if (bar && pct != null) bar.style.width = pct + '%';
    if (box) box.dataset.ready = text === '就绪' ? '1' : '0';
  }

  function loadScript(src) {
    return new Promise((res, rej) => {
      const s = document.createElement('script');
      s.src = src;
      s.onload = res;
      s.onerror = () => rej(new Error('无法加载 ' + src));
      document.head.appendChild(s);
    });
  }

  function writeFile(path, text) {
    const full = PY_ROOT + '/' + path;
    const dir = full.split('/').slice(0, -1).join('/');
    py.FS.mkdirTree(dir);
    py.FS.writeFile(full, text, { encoding: 'utf8' });
  }

  function persist() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      try {
        localStorage.setItem(STATE_KEY, py.runPython('SS.export_state()'));
      } catch (e) {
        console.warn('[pybridge] 存档写入失败', e);
      }
    }, 250);
  }

  window.__STATIC_MODE__ = true;

  window.__PY_READY__ = (async () => {
    try {
      ui('加载 Python 运行时…', 5);
      await loadScript(PYODIDE_URL + 'pyodide.js');
      py = await loadPyodide({ indexURL: PYODIDE_URL });

      ui('写入规则引擎…', 45);
      const bundle = window.ENGINE_BUNDLE || {};
      for (const path of Object.keys(bundle)) writeFile(path, bundle[path]);
      if (!Object.keys(bundle).length) {
        throw new Error('engine_bundle.js 未加载：请先运行 scripts/build_static.py');
      }

      ui('启动卡池与规则…', 65);
      await py.runPythonAsync(
        "import sys\n" +
        "sys.path.insert(0, '/home/pyodide/v2_web/py')\n" +
        "sys.path.insert(0, '/home/pyodide')\n" +
        "import static_server as SS\n"
      );

      ui('恢复本地存档…', 80);
      const saved = localStorage.getItem(STATE_KEY);
      if (saved) {
        try { py.runPython('SS.import_state(' + JSON.stringify(saved) + ')'); } catch (e) { console.warn(e); }
      }
      ui('登录本地账号…', 90);
      py.runPython('SS.auto_login()');

      window.pyApi = async (method, url, body) => {
        const [path, qs] = String(url).split('?');
        const query = {};
        if (qs) new URLSearchParams(qs).forEach((v, k) => { query[k] = v; });
        const res = py.runPython(
          'SS.handle(' + JSON.stringify(String(method || 'GET').toUpperCase()) + ','
          + JSON.stringify(path) + ','
          + JSON.stringify(JSON.stringify(body || {})) + ','
          + JSON.stringify(JSON.stringify(query)) + ')'
        );
        const parsed = JSON.parse(res);
        if (String(method || 'GET').toUpperCase() !== 'GET') persist();
        return parsed.data;
      };

      ui('就绪', 100);
      return true;
    } catch (e) {
      console.error('[pybridge]', e);
      ui('加载失败：' + (e && e.message ? e.message : e), 0);
      const box = document.getElementById('pyLoading');
      if (box) box.classList.add('failed');
      throw e;
    }
  })();
})();
