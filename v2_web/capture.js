// CDP 截图脚本：连接无头 Edge，打开对战页，注入真实对局 state，切到战斗屏并截图
const fs = require('fs');
const http = require('http');

const PORT = 9223;
const PAGE_URL = 'http://127.0.0.1:5210/index.html';
const STATE = JSON.parse(fs.readFileSync(process.argv[2] || 'state_tmp.json', 'utf-8'));
const OUT = process.argv[3] || 'battle_capture.png';
const BID = 'm2_9082';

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
  if (!page) {
    // 新建一个标签页
    page = await new Promise((resolve, reject) => {
      http.get({ host: '127.0.0.1', port: PORT, path: '/json/new?about:blank' }, res => {
        let d = ''; res.on('data', c => d += c); res.on('end', () => resolve(JSON.parse(d)));
      }).on('error', reject);
    });
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0;
  const waiting = new Map();
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
  };
  await new Promise(r => ws.onopen = r);
  const send = (method, params = {}) => new Promise(res => {
    const mid = ++id; waiting.set(mid, res); ws.send(JSON.stringify({ id: mid, method, params }));
  });
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  await send('Page.enable');
  await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: PAGE_URL });
  await sleep(2500); // 等页面与 app.js 初始化

  const st = STATE.state || STATE;
  const expr = `
    (function(){
      try {
        STATE = ${JSON.stringify(st)};
        BID = '${BID}';
        SEL = null;
        go('battle');
        return 'OK battle rendered';
      } catch(e){ return 'ERR ' + e.message + ' ' + e.stack; }
    })()
  `;
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true });
  console.log('inject:', JSON.stringify(r.result));
  await sleep(1200);

  const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  fs.writeFileSync(OUT, Buffer.from(shot.result.data, 'base64'));
  console.log('saved:', OUT, fs.statSync(OUT).size, 'bytes');
  ws.close();
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
