// CDP 截图：截取新手任务页（服务端 SESSION 需已登录一个未完成任务的新账号）
const fs = require('fs');
const http = require('http');
const PORT = 9223;
const PAGE_URL = 'http://127.0.0.1:5210/index.html';
const OUT = process.argv[2] || 'newbie_capture.png';
const VIEW = process.argv[3] || 'newbie';   // newbie | battle-with-discard

function getJSON(path) {
  return new Promise((resolve, reject) => {
    http.get({ host: '127.0.0.1', port: PORT, path }, res => {
      let d = ''; res.on('data', c => d += c); res.on('end', () => resolve(JSON.parse(d)));
    }).on('error', reject);
  });
}
(async () => {
  const targets = await getJSON('/json/list');
  let page = targets.find(t => t.type === 'page');
  if (!page) page = await new Promise((res, rej) => {
    http.get({ host: '127.0.0.1', port: PORT, path: '/json/new?about:blank' }, r => {
      let d = ''; r.on('data', c => d += c); r.on('end', () => res(JSON.parse(d)));
    }).on('error', rej);
  });
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const waiting = new Map();
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } };
  await new Promise(r => ws.onopen = r);
  const send = (method, params = {}) => new Promise(res => { const mid = ++id; waiting.set(mid, res); ws.send(JSON.stringify({ id: mid, method, params })); });
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: PAGE_URL });
  await sleep(3000);
  // 强制切到 lobby 并点击新手任务导航
  const expr = `
    (async function(){
      try {
        go('lobby');
        await loadNewbie();
        var nav = document.querySelector('.nav[data-view="newbie"]');
        $$('.nav').forEach(x=>x.classList.remove('active'));
        $$('.view').forEach(x=>x.classList.remove('active'));
        if (nav) nav.classList.add('active');
        document.getElementById('view-newbie').classList.add('active');
        renderNewbie();
        return 'screen=' + document.querySelector('.screen.active')?.id + ' view=' + document.querySelector('.view.active')?.id + ' navHidden=' + (nav?nav.hidden:'none');
      } catch(e){ return 'ERR ' + e.message; }
    })()
  `;
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  console.log('inject:', JSON.stringify(r.result));
  await sleep(1500);
  const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  fs.writeFileSync(OUT, Buffer.from(shot.result.data, 'base64'));
  console.log('saved:', OUT, fs.statSync(OUT).size, 'bytes');
  ws.close(); process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
