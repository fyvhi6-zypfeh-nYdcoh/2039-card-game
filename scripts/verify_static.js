// 验证静态版：无头 Edge 打开 index_static.html，等待引擎就绪，抓控制台错误并截图
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const os = require('os');
const path = require('path');

const PORT = 9333;
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const PAGE = process.env.PAGE_URL || 'http://127.0.0.1:8099/index_static.html';
const OUT = process.argv[2] || 'static_verify.png';
const PROFILE = path.join(os.tmpdir(), 'edge_static_' + Date.now());

const getJSON = (p) => new Promise((res, rej) => {
  http.get({ host: '127.0.0.1', port: PORT, path: p }, r => {
    let d = ''; r.on('data', c => d += c); r.on('end', () => { try { res(JSON.parse(d)); } catch (e) { rej(e); } });
  }).on('error', rej);
});

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

(async () => {
  const proc = spawn(EDGE, [
    '--headless=new', `--remote-debugging-port=${PORT}`, '--disable-gpu',
    '--no-first-run', '--no-default-browser-check', `--user-data-dir=${PROFILE}`,
    '--allow-file-access-from-files', 'about:blank'
  ], { stdio: 'ignore' });

  let targets = null;
  for (let i = 0; i < 60; i++) {
    try { targets = await getJSON('/json/list'); if (targets.length) break; } catch (e) { }
    await sleep(250);
  }
  if (!targets) { console.log('EDGE_START_FAIL'); proc.kill(); process.exit(1); }
  const page = targets.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  const pending = new Map();
  let id = 0;
  const send = (method, params = {}) => new Promise((res, rej) => {
    const mid = ++id;
    pending.set(mid, { res, rej });
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
  const logs = [];
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const { res, rej } = pending.get(m.id); pending.delete(m.id);
      m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result);
    } else if (m.method === 'Runtime.consoleAPICalled') {
      const txt = (m.params.args || []).map(a => a.value ?? a.description ?? '').join(' ');
      logs.push(m.params.type + ': ' + txt);
    } else if (m.method === 'Runtime.exceptionThrown') {
      logs.push('EXCEPTION: ' + (m.params.exceptionDetails.text || '') + ' ' +
        (m.params.exceptionDetails.exception?.description || ''));
    }
  };
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  await send('Runtime.enable');
  await send('Page.enable');
  await send('Page.navigate', { url: PAGE });

  let status = 'TIMEOUT';
  for (let i = 0; i < 180; i++) {
    await sleep(1000);
    try {
      const r = await send('Runtime.evaluate', {
        expression: `(() => { const b=document.getElementById('pyLoading');
          const msg=document.getElementById('pyLoadingMsg');
          return JSON.stringify({ready: !!window.pyApi, hide: b?b.dataset.ready:'?',
            msg: msg?msg.textContent:'', failed: b?b.classList.contains('failed'):false}); })()`,
        returnByValue: true
      });
      const s = JSON.parse(r.result.value);
      if (s.ready) { status = 'READY'; console.log('loaded at', i + 1, 's, msg=', s.msg); break; }
      if (s.failed) { status = 'FAILED'; console.log('failed msg=', s.msg); break; }
      if (i % 10 === 0) console.log('...', i + 1, 's', s.msg);
    } catch (e) { }
  }

  if (status === 'READY') {
    for (let i = 0; i < 25; i++) {
      await sleep(600);
      const q = await send('Runtime.evaluate', {
        expression: `(document.querySelector('.screen.active')||{}).id || ''`,
        returnByValue: true });
      if (q.result.value === 'scr-lobby') { console.log('lobby ready at', i, 'x0.6s'); break; }
    }
    const r = await send('Runtime.evaluate', {
      expression: `(async () => {
        const boot = await window.pyApi('GET','/api/bootstrap');
        const cards = await window.pyApi('GET','/api/cards?country=yixiwei&rarity=special&size=20');
        const deck = await window.pyApi('POST','/api/deck/auto',{main:'yixiwei',allies:[]});
        const battle = await window.pyApi('POST','/api/battle/start',{deck:deck.deck});
        return JSON.stringify({
          pool: boot.pool_size, nations: boot.nations.length,
          silvers: cards.total, deckCards: (deck.deck||{}).cards?.length || 0,
          battleOk: battle.ok, battleId: battle.id,
          screen: (document.querySelector('.screen.active')||{}).id || ''
        });
      })()`, awaitPromise: true, returnByValue: true
    });
    console.log('SMOKE', r.result.value);
  }

  const shot = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(OUT, Buffer.from(shot.data, 'base64'));
  console.log('status:', status, '| screenshot:', OUT);
  if (logs.length) console.log('console:\n' + logs.slice(-25).join('\n'));
  ws.close(); proc.kill();
  process.exit(status === 'READY' ? 0 : 1);
})();
