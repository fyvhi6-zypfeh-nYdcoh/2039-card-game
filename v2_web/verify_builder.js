/* 构筑器验收：详细卡面 / 详情弹层 / 金卡 1 张 · 银卡 2 张 */
const fs = require('fs');
const path = require('path');
const {JSDOM} = require('jsdom');

const BASE = 'http://127.0.0.1:5210';
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8')
  .replace(/<script src="app\.js[^"]*"><\/script>/, '');
const appjs = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');

const errors = [];
(async () => {
  const dom = new JSDOM(html, {url: BASE + '/', runScripts: 'outside-only', pretendToBeVisual: true});
  const w = dom.window;
  w.fetch = (u, opt) => globalThis.fetch(BASE + u, opt);
  w.addEventListener('error', (e) => errors.push('window: ' + (e.message || e.error)));
  w.console.error = (...a) => errors.push('console.error: ' + a.join(' '));
  const $ = (s) => w.document.querySelector(s);
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));

  w.eval(appjs);
  await sleep(700);
  $('#authUser').value = '马蒂厄'; $('#authPwd').value = '2039';
  $('#btnAuth').click();
  for (let i = 0; i < 60 && !($('#btnEnter') && !$('#btnEnter').disabled); i++) await sleep(200);
  try { $('#btnEnter').click(); } catch (e) {}
  await sleep(1200);
  w.document.querySelector('.nav[data-view="deck"]').click();
  await sleep(1600);

  const pool = () => Array.from(w.document.querySelectorAll('#edPool .card'));
  console.log('可选提示:', ($('#edPoolInfo').textContent || '').replace(/\s+/g, ' ').trim());
  const first = pool()[0];
  console.log('卡面含效果文本:', !!first.querySelector('.ctext'),
    '|', (first.querySelector('.ctext') || {}).textContent.slice(0, 40));
  console.log('卡面底部:', (first.querySelector('.cfoot') || {}).textContent.replace(/\s+/g, ' '));

  // 详情弹层
  first.querySelector('.det').click();
  await sleep(100);
  console.log('详情弹层打开:', !$('#cardModal').hidden,
    '| 标题:', ($('#cardModalBody .cm-name') || {}).textContent,
    '| 上限标签:', Array.from(w.document.querySelectorAll('#cardModalBody .cmtag')).map(x => x.textContent).join(' / '));
  $('#cardModalX').click();
  console.log('弹层关闭:', $('#cardModal').hidden);

  // 金卡 / 银卡连点
  for (const rar of ['elite', 'special']) {
    const el = pool().find(c => c.className.includes('r-' + rar));
    if (!el) { console.log(rar, '未找到'); continue; }
    const id = el.dataset.id, name = el.querySelector('.cname').textContent;
    for (let k = 0; k < 5; k++) {
      const cur = pool().find(c => c.dataset.id === id);
      if (!cur) break;
      cur.click();
      await sleep(60);
    }
    const cur = pool().find(c => c.dataset.id === id);
    console.log(`${rar} ${name} → 计数`, (cur.querySelector('.cfoot .cap') || {}).textContent,
      '| 是否变暗(已满):', cur.className.includes('capped'));
  }

  // 构筑区
  console.log('构筑区卡数:', w.document.querySelectorAll('#edDeck .card').length,
    '| 计数:', $('#edCount').textContent,
    '| 状态:', ($('#edStat').textContent || '').replace(/\s+/g, ' ').trim().slice(0, 90));

  // 卡组里也有详情按钮与减号
  const d0 = w.document.querySelector('#edDeck .card');
  console.log('构筑区卡底部:', (d0.querySelector('.cfoot') || {}).textContent.replace(/\s+/g, ' '));

  console.log(errors.length ? '\n✗ 错误:\n' + errors.join('\n') : '\n✓ 无 JS 运行时错误');
  process.exit(errors.length ? 1 : 0);
})();
