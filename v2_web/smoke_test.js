/* 前端冒烟测试（jsdom）：加载 → 主界面 → 匹配 → 对战 → 结束回合
   运行： NODE_PATH=<workspace>/node_modules node v2_web/smoke_test.js
   需要 v2_server.py 已在 127.0.0.1:5210 运行 */
const fs = require('fs');
const path = require('path');
const {JSDOM} = require('jsdom');

const BASE = 'http://127.0.0.1:5210';
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8')
  .replace('<script src="app.js"></script>', '');
const appjs = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');

const errors = [];
process.on('unhandledRejection', (e) => errors.push('unhandledRejection: ' + (e && e.message)));

(async () => {
  const dom = new JSDOM(html, {url: BASE + '/', runScripts: 'outside-only', pretendToBeVisual: true});
  const w = dom.window;
  w.fetch = (u, opt) => globalThis.fetch(BASE + u, opt);
  w.addEventListener('error', (e) => errors.push('window error: ' + (e.message || e.error)));
  w.console.error = (...a) => errors.push('console.error: ' + a.join(' '));

  const $ = (s) => w.document.querySelector(s);
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  const waitFor = async (fn, label, timeout = 15000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      if (fn()) return true;
      await sleep(120);
    }
    errors.push('超时未完成: ' + label);
    return false;
  };

  w.eval(appjs);

  // 1. 登录界面
  await waitFor(() => $('#scr-auth') && $('#scr-auth').classList.contains('active'), '登录界面');
  console.log('✓ 登录界面已显示，提示:', ($('#authHint').textContent || '').trim().slice(0, 40));
  $('#authUser').value = '马蒂厄';
  $('#authPwd').value = '2039';
  $('#btnAuth').click();

  // 2. 加载界面（登录后）
  await waitFor(() => $('#btnEnter') && !$('#btnEnter').disabled, '加载流程');
  console.log('✓ 加载完成，进度', $('#loadPct').textContent, '| 步骤', w.document.querySelectorAll('#loadSteps li.done').length);

  // 3. 进入主界面
  await waitFor(() => $('#scr-lobby').classList.contains('active')
    && $('#hudCoin').textContent !== '0' && $('#hudCoin').textContent !== '', '主界面渲染（含档案）');
  console.log('✓ 主界面：HUD', $('#hudName').textContent, '|', $('#hudRank').textContent,
    '| 金币', $('#hudCoin').textContent, '| 收藏', $('#hudCol').textContent);

  // 3a. 军械库组卡：自动填充 → 保存
  w.document.querySelector('.nav[data-view="deck"]').click();
  await waitFor(() => w.document.querySelectorAll('#edPool .card').length > 0, '构筑器卡池');
  console.log('  构筑器：可选卡', w.document.querySelectorAll('#edPool .card').length, '张');
  $('#edName').value = '冒烟测试卡组';
  $('#btnEdAuto').click();
  await waitFor(() => ($('#edCount').textContent || '').startsWith('40'), '自动填充 40 张');
  console.log('  自动填充:', $('#edCount').textContent, '|', ($('#edStat').textContent || '').trim().slice(0, 28));
  $('#btnEdSave').click();
  await waitFor(() => w.document.querySelectorAll('#deckPicker .dkcard').length > 0, '卡组已保存');
  console.log('✓ 卡组已保存并出现在作战指挥：', w.document.querySelectorAll('#deckPicker .dkcard').length, '套');
  w.document.querySelector('.nav[data-view="home"]').click();

  // 3b. 选卡组
  w.document.querySelector('#deckPicker .dkcard').click();
  await waitFor(() => ($('#dkName').textContent || '').includes('冒烟测试卡组'), '选中卡组');
  console.log('  选中卡组:', $('#dkName').textContent, '|', $('#dkSum').textContent.slice(0, 40));

  // 3. 匹配
  $('#btnMatch').click();
  await waitFor(() => $('#scr-match').classList.contains('active'), '进入匹配界面');
  console.log('✓ 匹配中：', $('#matchTitle').textContent, '| 队列', $('#matchQueue').textContent);
  await waitFor(() => !$('#vsStage').hidden, '匹配到对手', 25000);
  console.log('✓ 找到对手：', $('#vsFoeName').textContent, '|', $('#vsFoeSub').textContent);

  // 4. 对战
  $('#btnEnterBattle').click();
  await waitFor(() => $('#scr-battle').classList.contains('active')
    && w.document.querySelectorAll('#line0 .slot').length === 5, '进入对战');
  console.log('✓ 对战界面：手牌', w.document.querySelectorAll('#hand .card').length,
    '张 | 我方总部', $('#meHp').textContent, '敌方总部', $('#btFoeHp').textContent);

  // 部署所有能出的牌
  let deployed = 0;
  for (const el of Array.from(w.document.querySelectorAll('#hand .card'))) {
    el.click();
    await sleep(260);
    deployed++;
  }
  console.log('  尝试部署', deployed, '张 → 场上我方单位',
    Array.from(w.document.querySelectorAll('#line0 .slot .card')).length);

  // 选中我方单位（跳过总部），并尝试攻击
  const mine = w.document.querySelector('#line0 .slot .card:not(.hq)');
  if (mine) {
    mine.parentElement.click();
    await sleep(250);
    console.log('  选中单位:', ($('#selInfo').textContent || '').slice(0, 70).replace(/\s+/g, ' '));
    const tg = w.document.querySelector('.slot.target');
    if (tg) { tg.click(); await sleep(300); console.log('  发起攻击 →', $('#hint').textContent.slice(0, 40)); }
    else console.log('  本回合无可攻击目标（单位刚部署 / 无相邻敌人）');
  } else console.log('  场上暂无我方非总部单位');

  // 结束回合
  const t1 = $('#turnInfo').textContent;
  $('#btnEnd').click();
  await sleep(1500);
  console.log('✓ 回合推进:', t1, '→', $('#turnInfo').textContent,
    '| 敌方总部', $('#btFoeHp').textContent, '| 日志', w.document.querySelectorAll('#log div').length, '行');

  // 5. 军械库 · 我的收藏
  $('.nav[data-view="deck"]').click();
  await sleep(1200);
  console.log('✓ 军械库收藏:', $('#colCount').textContent || '(空)', '| 渲染',
    w.document.querySelectorAll('#colGrid .card').length, '张');

  // 6. 卡库视图
  $('.nav[data-view="library"]').click();
  await sleep(1200);
  console.log('✓ 卡库:', $('#libCount').textContent, '| 渲染',
    w.document.querySelectorAll('#libGrid .card').length, '张');

  // 6. 后勤补给
  $('.nav[data-view="collection"]').click();
  await sleep(1200);
  console.log('✓ 后勤：研发条', w.document.querySelectorAll('#rpList .rp-item').length,
    '| 收藏', w.document.querySelectorAll('#colProgress .rp-item').length);

  // 7. 规则
  $('.nav[data-view="rules"]').click();
  await sleep(300);
  console.log('✓ 规则面板:', w.document.querySelectorAll('#rulesBox .panel').length, '块');

  console.log(errors.length ? '\n✗ 错误:\n' + errors.join('\n') : '\n✓ 无 JS 运行时错误');
  process.exit(errors.length ? 1 : 0);
})();
