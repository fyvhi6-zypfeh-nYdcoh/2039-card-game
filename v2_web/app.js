/* ==========================================================================
   2039 · 军科时代 卡牌对决 v2 —— 前端
   界面流：加载 → 主界面(指挥中心) → 匹配 → 对战 → 结算
   ========================================================================== */
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const api = async (u, opt) => {
  // 静态模式：请求直接交给浏览器内的 Python 引擎
  if (window.pyApi) {
    const method = (opt && opt.method) || 'GET';
    let body = null;
    if (opt && opt.body) {
      try { body = JSON.parse(opt.body); } catch (e) { body = null; }
    }
    return window.pyApi(method, u, body);
  }
  return (await fetch(u, opt)).json();
};
const post = (u, body) => api(u, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});

let BOOT = null, PROFILE = null, MYDECKS = [];
let SESSION_USER = null;
let CUR = '万无黑币';   // 货币单位（由服务端 bootstrap 下发）
let BID = null, STATE = null, SEL = null, OPP = null;
let CUR_DECK = null, CUR_CARDS = [], LAST_FOE = null, CUR_DECK_ID = null;
let PICK = {main: 'baqian', allies: []};
let MODE = 'ai';
let FEED = [];
let LIB = {page: 1, size: 60};
let MATCH = {timer: null, t0: 0};

const RAR = {elite: '精英', special: '特殊', limited: '优秀', standard: '普通'};
const RARCAP = {elite: 1, special: 2, limited: 3, standard: 4};
// 硬规则：金卡（精英）1 张 / 银卡（特殊）2 张。服务端 max_copies 只做下限校验，
// 前端以这张表为准，避免任何来源的卡把它拉高。
const CAP_FIXED = {elite: 1, special: 2};
function capOf(c) {
  if (!c) return 1;
  if (CAP_FIXED[c.rarity] != null) return CAP_FIXED[c.rarity];
  const base = RARCAP[c.rarity] || 4;
  const srv = Number(c.max_copies);
  return Number.isFinite(srv) && srv > 0 ? Math.min(srv, base) : base;
}
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

/* 统一提示条（构筑器所有反馈都走这里，不再只改标题小字） */
function toast(msg, type = 'info') {
  const wrap = document.getElementById('toastWrap');
  if (!wrap) return;
  const el = document.createElement('div');
  el.className = 'toast ' + type;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => el.classList.add('out'), 1700);
  setTimeout(() => el.remove(), 2200);
}
const nationsOf = (t) => (BOOT ? BOOT.nations.filter(n => n.tier === t) : []);
const natByCode = (c) => (BOOT ? BOOT.nations.find(n => n.code === c) : null);

/* ========================================================== 屏幕切换 */
function go(scr) {
  $$('.screen').forEach(s => s.classList.remove('active'));
  $('#scr-' + scr).classList.add('active');
  if (scr === 'lobby') refreshLobby();
  if (scr === 'battle') renderBoard();
}

/* ========================================================== 登录 / 注册 */
let AUTH_TAB = 'login';

$$('.atab').forEach(b => b.onclick = () => {
  $$('.atab').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  AUTH_TAB = b.dataset.tab;
  $('#btnAuth').textContent = AUTH_TAB === 'login' ? '登 录' : '注 册 并 进 入';
  $('#authMsg').textContent = '';
});

function authFail(msg) {
  $('#authMsg').textContent = msg;
  $('#authMsg').className = 'auth-msg bad';
}

async function doAuth() {
  const user = $('#authUser').value.trim();
  const pwd = $('#authPwd').value;
  if (!user || !pwd) return authFail('请填写用户名和密码');
  const url = AUTH_TAB === 'login' ? '/api/auth/login' : '/api/auth/register';
  let r;
  try { r = await post(url, {user, pwd}); } catch (e) { return authFail('连接服务器失败'); }
  if (!r.ok) return authFail(r.msg || '失败');
  if (AUTH_TAB === 'reg') {
    // 注册后直接登录
    const r2 = await post('/api/auth/login', {user, pwd});
    if (!r2.ok) return authFail(r2.msg || '登录失败');
  }
  SESSION_USER = user;
  $('#authMsg').textContent = '';
  go('loading');
  await bootAfterAuth();
}

$('#btnAuth').onclick = doAuth;
$('#authPwd').onkeydown = (e) => { if (e.key === 'Enter') doAuth(); };
$('#authUser').onkeydown = (e) => { if (e.key === 'Enter') $('#authPwd').focus(); };

$('#btnLogout').onclick = async () => {
  await post('/api/auth/logout', {});
  SESSION_USER = null; CUR_DECK = null; CUR_DECK_ID = null; MYDECKS = [];
  $$('.screen').forEach(s => s.classList.remove('active'));
  $('#scr-auth').classList.add('active');
  $('#authMsg').textContent = '已登出，可登录其它账号';
  $('#authMsg').className = 'auth-msg';
  init();
};

async function bootAfterAuth() {
  await runLoading();
  CUR = (BOOT && BOOT.currency_name) || '万无黑币';
  if ($('#pCoinLabel')) $('#pCoinLabel').textContent = CUR;
  if ($('#rsCoinLabel')) $('#rsCoinLabel').textContent = CUR;
  const natOpts = '<option value="">全部</option>' + BOOT.nations.map(n => `<option value="${n.code}">${esc(n.name)}（${n.tier_name}）</option>`).join('');
  $('#fCountry').innerHTML = natOpts;
  $('#cCountry').innerHTML = natOpts;
  $('#pNation').innerHTML = '<option value="">通用（全国家）</option>' + BOOT.nations.map(n => `<option value="${n.code}">${esc(n.name)}</option>`).join('');
  $('#pWeight').innerHTML = BOOT.weights.map(w => `<option value="${w}">权重 ${w.toFixed(1)} 卡包</option>`).join('');
  initBuilder();
  go('lobby');
}

/* ========================================================== 加载界面 */
const STEPS = [
  ['连接指挥中心', async () => { await api('/api/health'); }],
  ['载入卡池与国家数据', async () => { BOOT = await api('/api/bootstrap'); }],
  ['校验国家配额（主国6 / 盟国8）', async () => {
    if (!nationsOf('main').length || !nationsOf('ally').length) throw new Error('国家数据为空');
  }],
  ['读取指挥官档案', async () => { PROFILE = await api('/api/profile'); }],
  ['同步卡组与收藏进度', async () => {
    MYDECKS = (await api('/api/decks')).decks || [];
  }],
  ['预置作战条例', async () => { renderRules(); }],
  ['战场准备完毕', async () => {}],
];

async function runLoading() {
  const box = $('#loadSteps');
  box.innerHTML = STEPS.map((s, i) => `<li class="wait" data-i="${i}">${esc(s[0])}</li>`).join('');
  const lis = $$('#loadSteps li');
  for (let i = 0; i < STEPS.length; i++) {
    lis[i].className = 'run';
    $('#loadStatus').textContent = STEPS[i][0] + '…';
    try { await STEPS[i][1](); } catch (e) { $('#loadStatus').textContent = '失败：' + e.message; return; }
    lis[i].className = 'done';
    const pct = Math.round((i + 1) / STEPS.length * 100);
    $('#loadFill').style.width = pct + '%';
    $('#loadPct').textContent = pct + '%';
    await new Promise(r => setTimeout(r, 170));
  }
  $('#loadStatus').textContent = '全部系统就绪';
  const b = $('#btnEnter');
  b.disabled = false;
  b.focus();
}
$('#btnEnter').onclick = () => go('lobby');

/* ========================================================== HUD / 主界面 */
function rankOf(games, wins) {
  const w = wins || 0;
  if (w >= 120) return ['元帅', 'M'];
  if (w >= 60) return ['钻石', 'D'];
  if (w >= 30) return ['铂金', 'P'];
  if (w >= 14) return ['黄金', 'I'];
  if (w >= 5) return ['白银', 'II'];
  return ['青铜', 'III'];
}

function updateHud() {
  if (!PROFILE || !BOOT) return;
  const g = (PROFILE.stats || {}).games || 0, w = (PROFILE.stats || {}).wins || 0;
  const [rk, ri] = rankOf(g, w);
  $('#hudName').textContent = '指挥官 · ' + (PROFILE.user || 'commander');
  $('#hudAvatar').textContent = (PROFILE.user || 'C').slice(0, 1).toUpperCase();
  $('#hudRank').textContent = `${rk} ${ri} · Lv.${Math.floor(g / 4) + 1}`;
  $('#hudCoin').textContent = PROFILE.currency;
  $('#hudScrap').textContent = PROFILE.scrap;
  const rp = Object.values(PROFILE.rp || {}).reduce((a, b) => a + b, 0);
  $('#hudRp').textContent = rp;
  $('#hudCol').textContent = (PROFILE.progress ? PROFILE.progress.percent : 0) + '%';
  $('#hudRecord').textContent = `${w} 胜 ${g - w} 负`;
  $('#sidePool').textContent = BOOT.pool_size;
  $('#hudCoinLabel').textContent = BOOT.currency_name || '万无黑币';
  const nm = [['主国', 'main'], ['盟国', 'ally']]
    .map(([t, k]) => `${t}${nationsOf(k).length}`).join(' · ');
  $('#sideNations').textContent = nm;
}

async function refreshLobby() {
  PROFILE = await api('/api/profile');
  updateHud();
  renderNations();
  renderBrief();
  renderSideRp();
  renderFeed();
  renderMyDecks();
  renderDeckPicker();
  loadLibrary();
  loadCollection();
  loadProgress();
  renderPackOdds();
  loadNewbie();
}

/* ---------- 国家选择 ---------- */
function natHtml(n, on) {
  return `<div class="nat ${on ? 'on' : ''}" data-code="${n.code}" style="--nc:${n.color}">
    <div class="nn">${esc(n.short)}<span class="nx">✦</span></div>
    <div class="ns">${esc(n.name)}</div>
    <div class="nq">${n.rarity.elite}:${n.rarity.special}:${n.rarity.limited}:${n.rarity.standard}</div>
    <div class="ns">${esc(n.style)} · ${n.cards} 张</div>
    ${n.kards ? `<div class="nk">KARDS ${esc(n.kards.ref)} · ${esc(n.kards.play)}</div>` : ''}
  </div>`;
}

function renderNations() {
  // 国家选择已移到「军械库」的构筑器里（作战指挥只负责选卡组）
  renderBuilderNations();
}

function flash(msg) {
  const el = $('#edHint');
  if (!el) return;
  el.textContent = msg;
  el.style.color = 'var(--red)';
  setTimeout(() => { el.style.color = ''; renderEditorStat(); }, 1600);
}

/* ---------- 自动构筑 ---------- */
async function autoDeck(silent) {
  const r = await post('/api/deck/auto', {main: PICK.main, allies: PICK.allies});
  CUR_DECK = r.deck; CUR_CARDS = r.cards || [];
  LAST_SUMMARY = String(r.summary || '').replace(/\s*\n\s*/g, ' · ');
  showDeck();
  if (!silent) renderBrief();
}

function showDeck() {
  if (!CUR_DECK) return;
  const n = natByCode(CUR_DECK.main);
  const extra = (CUR_DECK.allies || []).map(natByCode).filter(Boolean).map(x => x.short).join(' / ');
  $('#dkName').textContent = `当前卡组：${n ? n.name : CUR_DECK.main}${extra ? ' + ' + extra : ''}`;
  const st = LAST_SUMMARY || '';
  $('#dkSum').textContent = `${CUR_DECK.cards.length} 张 · ${st}`;
  const panel = $('#deckPreviewPanel');
  panel.hidden = false;
  $('#deckPreviewCount').textContent = `（${CUR_DECK.cards.length} 张）`;
  const cnt = {};
  CUR_CARDS.forEach(c => cnt[c.id] = (cnt[c.id] || 0) + 1);
  const seen = new Set();
  $('#deckPreview').innerHTML = CUR_CARDS.filter(c => !seen.has(c.id) && seen.add(c.id))
    .map(c => cardHtml(c).replace(/<div class="rbadge">.*?<\/div>/,
      `<div class="rbadge">×${cnt[c.id]} / 上限 ${capOf(c)}</div>`)).join('');
}

let LAST_SUMMARY = '';

// 旧的「自动构筑 / 保存卡组」按钮已移到军械库构筑器（btnEdAuto / btnEdSave）

/* ---------- 侧栏 ---------- */
function renderBrief() {
  const n = natByCode(PICK.main);
  const un = PROFILE && PROFILE.unlocked ? (PROFILE.unlocked[PICK.main] || 1.0) : 1.0;
  const rp = PROFILE && PROFILE.rp ? (PROFILE.rp[PICK.main] || 0) : 0;
  const rows = [
    ['主国', n ? n.name : '—'],
    ['盟国', (PICK.allies.map(natByCode).filter(Boolean).map(x => x.short).join('、') || '—')],
    ['已解锁权重', 'W' + Number(un).toFixed(1)],
    ['主国研发点', rp],
    ['卡组规模', CUR_DECK ? CUR_DECK.cards.length + ' / 40' : '—'],
    ['总部防御', '20'],
    ['对战模式', MODE === 'ai' ? '人机训练' : '模拟排位'],
  ];
  $('#briefBox').innerHTML = rows.map(([k, v]) =>
    `<div class="kv"><span>${k}</span><b>${esc(String(v))}</b></div>`).join('');
}

function renderSideRp() {
  if (!PROFILE) return;
  const th = BOOT.research.thresholds;
  $('#sideRp').innerHTML = nationsOf('main').map(n => {
    const have = PROFILE.rp[n.code] || 0;
    const unlocked = PROFILE.unlocked[n.code] || 1.0;
    const nextW = BOOT.weights.find(w => w > unlocked);
    const need = nextW ? th[nextW] : 0;
    const pct = need ? Math.min(100, Math.round(have / need * 100)) : 100;
    return `<div class="rp-item"><b>${esc(n.short)}</b> ${have}${nextW ? ` → W${nextW.toFixed(1)}` : ' 全解锁'}
      <div class="bar"><i style="width:${pct}%"></i></div></div>`;
  }).join('');
}

function renderFeed() {
  $('#feedBox').innerHTML = FEED.length
    ? FEED.slice(0, 8).map(f => `<div class="fitem ${f.win ? 'win' : 'lose'}">${f.win ? '胜' : '负'} · ${esc(f.text)}</div>`).join('')
    : '<span class="muted tiny">暂无战报</span>';
}

function renderMyDecks() {
  $('#myDecks').innerHTML = MYDECKS.length ? MYDECKS.map(d => `
    <div class="ditem" data-id="${d.id}">
      <div><b>${esc(d.name)}</b> <span class="dtag ${d.ok ? 'dok' : 'dbad'}">${d.ok ? '合法' : '违规'}</span>
        <div class="muted tiny">${esc((d.summary || '').replace(/\n/g, ' '))}</div></div>
      <div class="dtag">${(d.deck.cards || []).length} 张</div>
    </div>`).join('') : '<span class="muted tiny">还没有保存的卡组，去「作战指挥」自动构筑后保存。</span>';
  $$('#myDecks .ditem').forEach(el => {
    const id = el.dataset.id;
    const ed = document.createElement('button');
    ed.className = 'minibtn'; ed.textContent = '编辑';
    ed.onclick = (e) => { e.stopPropagation(); editDeck(id); };
    const del = document.createElement('button');
    del.className = 'minibtn danger'; del.textContent = '删除';
    del.onclick = async (e) => {
      e.stopPropagation();
      if (!confirm('删除这套卡组？')) return;
      const r = await post('/api/decks/delete', {id});
      MYDECKS = r.decks || [];
      renderMyDecks(); renderDeckPicker();
    };
    el.querySelector('.dtag:last-child')?.after(del);
    el.querySelector('.dtag:last-child')?.after(ed);
    el.onclick = () => {
    const d = MYDECKS.find(x => x.id === id);
    if (!d) return;
    $$('#myDecks .ditem').forEach(x => x.classList.remove('on'));
    el.classList.add('on');
    CUR_DECK = d.deck;
    PICK = {main: d.deck.main, allies: d.deck.allies || []};
    LAST_SUMMARY = String(d.summary || '').replace(/\s*\n\s*/g, ' · ');
    $('#deckDetailPanel').hidden = false;
    $('#deckDetail').textContent = d.summary || '';
    $('#deckDetailGrid').innerHTML = '';
    // 回填卡面
    fetchCardsByIds(d.deck.cards || []).then(cards => {
      CUR_CARDS = cards;
      const cnt = {};
      cards.forEach(c => cnt[c.id] = (cnt[c.id] || 0) + 1);
      const seen = new Set();
      $('#deckDetailGrid').innerHTML = cards.filter(c => !seen.has(c.id) && seen.add(c.id))
        .map(c => cardHtml(c, {attrs: `data-id="${c.id}"`}).replace(/<div class="rbadge">.*?<\/div>/,
          `<div class="rbadge">×${cnt[c.id]} / 上限 ${capOf(c)}</div>`)).join('');
      bindCardInfo('#deckDetailGrid', cards);
      renderNations();
      showDeck();
    });
    };
  });
}

/* ========================================================== 作战指挥：选择卡组 */
function renderDeckPicker() {
  const box = $('#deckPicker');
  if (!box) return;
  if (!MYDECKS.length) {
    box.innerHTML = '<div class="muted">还没有卡组。点下方「去军械库组卡」创建第一套卡组。</div>';
    return;
  }
  box.innerHTML = MYDECKS.map(d => {
    const dk = d.deck || {};
    const main = natByCode(dk.main);
    const extra = (dk.allies || []).map(natByCode).filter(Boolean);
    const n = (dk.cards || []).length;
    return `<div class="dkcard ${CUR_DECK_ID === d.id ? 'on' : ''}" data-id="${d.id}"
        style="--nc:${main ? main.color : '#888'}">
      <div class="dkc-top">
        <b>${esc(d.name)}</b>
        <span class="dtag ${d.ok ? 'dok' : 'dbad'}">${d.ok ? '合法' : '违规'}</span>
      </div>
      <div class="dkc-nat">${esc(main ? main.name : dk.main)}${extra.length ? ' + ' + extra.map(x => esc(x.short)).join(' / ') : ''}</div>
      <div class="dkc-num">${n} / 40 张</div>
      <div class="muted tiny">${esc(String(d.summary || '').replace(/\n/g, ' ').slice(0, 60))}</div>
    </div>`;
  }).join('');
  $$('#deckPicker .dkcard').forEach(el => el.onclick = () => pickDeck(el.dataset.id));
}

function pickDeck(id) {
  const d = MYDECKS.find(x => x.id === id);
  if (!d) return;
  CUR_DECK_ID = id;
  CUR_DECK = d.deck;
  PICK = {main: d.deck.main, allies: d.deck.allies || []};
  LAST_SUMMARY = String(d.summary || '').replace(/\s*\n\s*/g, ' · ');
  renderDeckPicker();
  const main = natByCode(d.deck.main);
  $('#dkName').textContent = `当前卡组：${esc(d.name)}（${main ? main.name : d.deck.main}）`;
  $('#dkSum').textContent = `${(d.deck.cards || []).length} 张 · ${d.ok ? '合法' : '违规'} · ${LAST_SUMMARY}`;
  fetchCardsByIds(d.deck.cards || []).then(cards => {
    CUR_CARDS = cards;
    $('#deckPreviewPanel').hidden = false;
    $('#deckPreviewCount').textContent = `${d.deck.cards.length} 张`;
    // 同名卡合并成一张显示 ×N，和卡组详情/构筑区口径一致
    const cnt = {};
    cards.forEach(c => cnt[c.id] = (cnt[c.id] || 0) + 1);
    const seen = new Set();
    $('#deckPreview').innerHTML = cards.filter(c => !seen.has(c.id) && seen.add(c.id))
      .map(c => cardHtml(c, {small: true}).replace(/<div class="rbadge">.*?<\/div>/,
        `<div class="rbadge">×${cnt[c.id]} / 上限 ${capOf(c)}</div>`)).join('');
  });
}

$('#btnGoBuild').onclick = () => {
  $$('.nav').forEach(x => x.classList.remove('active'));
  $$('.view').forEach(x => x.classList.remove('active'));
  document.querySelector('.nav[data-view="deck"]').classList.add('active');
  $('#view-deck').classList.add('active');
  loadEditorPool();
};

/* ========================================================== 军械库：卡组构筑 */
let EDITOR = {id: null, name: '', main: 'baqian', allies: [], cards: []};
let ED_POOL = [];

function initBuilder() {
  const sel = $('#edMain');
  sel.innerHTML = nationsOf('main').map(n => `<option value="${n.code}">${esc(n.name)}</option>`).join('');
  EDITOR.main = sel.value || (nationsOf('main')[0] || {}).code || 'baqian';
  sel.onchange = () => {
    const had = EDITOR.cards.length;
    EDITOR.main = sel.value;
    EDITOR.allies = []; EDITOR.cards = [];
    renderBuilderNations();
    loadEditorPool();
    if (had) toast(`已切换主国，构筑清空（原有 ${had} 张）`, 'warn');
  };
  ['#edCountry', '#edKind', '#edRar', '#edCost'].forEach(s => ($(s).onchange = renderEditorPool));
  $('#edQ').oninput = renderEditorPool;
  renderBuilderNations();
  loadEditorPool();
}

function renderBuilderNations() {
  const host = '#edAllies';
  $(host).innerHTML = nationsOf('ally').map(n => natHtml(n, EDITOR.allies.includes(n.code))).join('');
  $$(`${host} .nat`).forEach(el => el.onclick = () => {
    const code = el.dataset.code;
    const l = EDITOR.allies;
    if (l.includes(code)) l.splice(l.indexOf(code), 1);
    else if (l.length >= 2) { flash('除主国外最多只能带 2 个盟国'); return; }
    else l.push(code);
    EDITOR.cards = EDITOR.cards.filter(id => {
      const c = ED_POOL.find(x => x.id === id);
      return c && nationAllowed(c.country);
    });
    renderBuilderNations();
    loadEditorPool();
  });
  // 主国下拉同步
  if ($('#edMain').value !== EDITOR.main) $('#edMain').value = EDITOR.main;
}

function nationAllowed(code) {
  return code === EDITOR.main || EDITOR.allies.includes(code);
}

async function loadEditorPool() {
  const codes = [EDITOR.main, ...EDITOR.allies].filter(Boolean);
  const r = await api('/api/cards?countries=' + encodeURIComponent(codes.join(',')) + '&size=600');
  ED_POOL = (r.items || []).filter(c => c.kind !== 'hq');
  // 载入/编辑历史卡组时按同名上限裁一遍（金 1 / 银 2 / 优秀 3 / 普通 4）
  const byId = {};
  ED_POOL.forEach(c => byId[c.id] = c);
  const used = {};
  const kept = [];
  let removed = 0, dropped = 0;
  (EDITOR.cards || []).forEach(id => {
    const c = byId[id];
    if (!c) { dropped++; return; }      // 不属于当前所选国家 / 卡池里没有 → 直接丢掉
    const cap = capOf(c);
    const n = used[id] || 0;
    if (n >= cap) { removed++; return; }
    used[id] = n + 1;
    kept.push(id);
  });
  if (removed || dropped) {
    EDITOR.cards = kept;
    if (dropped) toast(`已移除 ${dropped} 张不在本卡组国家范围内的卡`, 'warn');
    if (removed) toast(`已按同名上限裁掉 ${removed} 张重复卡（金卡 1 / 银卡 2）`, 'warn');
  }
  const usedCodes = [...new Set(codes)];
  $('#edCountry').innerHTML = '<option value="">全部可选</option>' +
    usedCodes.map(c => `<option value="${c}">${esc((natByCode(c) || {}).name || c)}</option>`).join('');
  renderEditorPool();
  renderEditor();
}

function renderEditorPool() {
  const q = ($('#edQ').value || '').trim();
  const country = $('#edCountry').value, kind = $('#edKind').value;
  const rar = $('#edRar').value, cost = $('#edCost').value;
  const all = ED_POOL.filter(c =>
    (!country || c.country === country) && (!kind || c.kind === kind) &&
    (!rar || c.rarity === rar) &&
    (!cost || (cost === '6' ? c.cost >= 6 : String(c.cost) === cost)) &&
    (!q || c.name.includes(q) || (c.text || '').includes(q)))
    .sort((a, b) => (a.cost - b.cost) || a.name.localeCompare(b.name));
  const cnt = {};
  EDITOR.cards.forEach(id => cnt[id] = (cnt[id] || 0) + 1);
  const shown = all.slice(0, 400);
  const info = $('#edPoolInfo');
  if (info) {
    info.innerHTML = `可选 <b>${all.length}</b> 张` +
      (all.length > shown.length ? `（列表仅显示前 ${shown.length} 张，用筛选缩小范围）` : '') +
      ' · 点击卡面加入卡组，点「详情」看完整信息';
  }
  $('#edPool').innerHTML = shown.map(c => {
    const have = cnt[c.id] || 0, cap = capOf(c);
    const full = have >= cap;
    const foot = `<span class="cap ${full ? 'full' : ''}">同名 ${have}/${cap}</span>` +
      `<span class="own">持有 ${c.owned || 0}</span>` +
      `<button class="det" data-det="${c.id}">详情</button>`;
    return cardHtml(c, {detail: true, foot, attrs: `data-id="${c.id}"`,
                        extraCls: full ? 'capped' : ''});
  }).join('') || '<span class="muted tiny">没有符合条件的卡</span>';
  $$('#edPool .card').forEach(el => {
    el.onclick = (ev) => {
      if (ev.target.classList.contains('det')) {
        openCardInfo(ED_POOL.find(x => x.id === el.dataset.id));
        return;
      }
      addCard(el.dataset.id);
    };
  });
}

function addCard(id) {
  const c = ED_POOL.find(x => x.id === id);
  if (!c) return;
  if (!nationAllowed(c.country)) return toast('该国不在本卡组的国家范围内', 'bad');
  const cap = capOf(c);
  const have = EDITOR.cards.filter(x => x === id).length;
  if (have >= cap) {
    const t = c.rarity === 'elite' ? '金卡（精英）' : c.rarity === 'special' ? '银卡（特殊）' : RAR[c.rarity] + '卡';
    return toast(`「${c.name}」是${t}，同名最多 ${cap} 张（当前 ${have} 张）`, 'bad');
  }
  if (EDITOR.cards.length >= 40) return toast('卡组已满 40 张', 'bad');
  EDITOR.cards.push(id);
  // 配额即时提醒（不拦，但要说清楚）
  const st = countTiers();
  if (st.ally > 15) toast(`盟国卡已 ${st.ally} 张，上限 15 张`, 'warn');
  renderEditorPool();
  renderEditor();
  if (!(st.ally > 15)) toast(`已加入「${c.name}」（${have + 1}/${cap}）`, 'ok');
}

function removeCard(id) {
  const i = EDITOR.cards.lastIndexOf(id);
  if (i >= 0) EDITOR.cards.splice(i, 1);
  renderEditorPool();
  renderEditor();
}

function countTiers() {
  const byId = {};
  ED_POOL.forEach(c => byId[c.id] = c);
  let main = 0, ally = 0;
  EDITOR.cards.forEach(id => {
    const c = byId[id];
    if (!c) return;
    if (c.country === EDITOR.main) main++;
    else if (EDITOR.allies.includes(c.country)) ally++;
  });
  return {main, ally};
}

function deckGroups() {
  const byId = {};
  ED_POOL.forEach(c => byId[c.id] = c);
  const cnt = {};
  EDITOR.cards.forEach(id => cnt[id] = (cnt[id] || 0) + 1);
  return Object.keys(cnt).map(id => ({c: byId[id], n: cnt[id]}))
    .filter(x => x.c)
    .sort((a, b) => (a.c.cost - b.c.cost) || a.c.name.localeCompare(b.c.name));
}

function renderEditor() {
  const uniq = deckGroups();
  $('#edCount').textContent = `${EDITOR.cards.length} / 40`;
  $('#edDeck').innerHTML = uniq.length ? uniq.map(({c, n}) => {
    const cap = capOf(c);
    const foot = `<span class="cap ${n >= cap ? 'full' : ''}">×${n} / ${cap}</span>` +
      `<button class="det" data-det="${c.id}">详情</button>` +
      `<button class="rm" data-rm="${c.id}" title="移除 1 张">−</button>`;
    return cardHtml(c, {detail: true, foot, attrs: `data-id="${c.id}"`});
  }).join('') : '<span class="muted tiny">从左侧点击卡牌加入卡组</span>';
  $$('#edDeck .card').forEach(el => {
    el.onclick = (ev) => {
      if (ev.target.classList.contains('det')) {
        openCardInfo(ED_POOL.find(x => x.id === el.dataset.id));
        return;
      }
      removeCard(el.dataset.id);
    };
  });
  renderEditorStat();
}

function renderEditorStat() {
  const uniq = deckGroups();
  const st = countTiers();
  const errs = [];
  if (EDITOR.cards.length !== 40) errs.push(`共 ${EDITOR.cards.length}/40 张`);
  if (st.main < 20) errs.push(`主国 ${st.main}/20`);
  if (st.ally > 15) errs.push(`盟国 ${st.ally} > 15`);
  // 同名上限（金卡 1 / 银卡 2 / 优秀 3 / 普通 4）—— 以前这里漏查，历史卡组能蒙过去
  const over = uniq.filter(({c, n}) => n > capOf(c));
  if (over.length) {
    errs.push('同名超限：' + over.map(({c, n}) =>
      `${c.name}×${n}（上限 ${capOf(c)}）`).join('、'));
  }
  const foreign = EDITOR.cards.filter(id => {
    const c = ED_POOL.find(x => x.id === id);
    return c && !nationAllowed(c.country);
  });
  if (foreign.length) errs.push(`有 ${foreign.length} 张卡不属于本卡组的国家`);
  const ok = !errs.length;
  const rows = errs.map(e => `<div class="es-row bad">✗ ${esc(e)}</div>`).join('');
  $('#edStat').innerHTML = `
    <div class="es-row ${ok ? 'ok' : 'bad'}">${ok ? '✓ 卡组合法，可保存' : '✗ 还不合法'}</div>
    ${rows}
    <div class="es-row muted tiny">主国 ${st.main} · 盟国 ${st.ally}　盟国 ${EDITOR.allies.length}/2　
      金卡上限 1 / 银卡上限 2</div>`;
  return ok && !over.length && !foreign.length;
}

$('#btnEdAuto').onclick = async () => {
  const r = await post('/api/deck/auto', {main: EDITOR.main, allies: EDITOR.allies});
  if (!r.deck) return;
  EDITOR.cards = (r.deck.cards || []).slice();
  renderEditorPool(); renderEditor();
  toast('已按费用曲线自动填充 40 张', 'ok');
};
$('#btnEdClear').onclick = () => {
  if (!EDITOR.cards.length) return;
  const ok = (typeof confirm === 'function') ? confirm('清空当前构筑？') : true;
  if (!ok) return;
  EDITOR.cards = []; renderEditorPool(); renderEditor();
};
$('#btnEdSave').onclick = async () => {
  // 硬规则先在前端拦一次：金卡 1 / 银卡 2，超限或跨国家一律不给存
  const uniq = deckGroups();
  const over = uniq.filter(({c, n}) => n > capOf(c));
  if (over.length) {
    return toast('同名超限，无法保存：' + over.map(({c, n}) =>
      `${c.name}×${n}(上限 ${capOf(c)})`).join('、'), 'bad');
  }
  const foreign = EDITOR.cards.filter(id => {
    const c = ED_POOL.find(x => x.id === id);
    return !c || !nationAllowed(c.country);
  });
  if (foreign.length) return toast(`有 ${foreign.length} 张卡不属于本卡组的国家，无法保存`, 'bad');
  const name = ($('#edName').value || '').trim() || `${(natByCode(EDITOR.main) || {}).short || ''}卡组`;
  const deck = {hq: 'hq_' + EDITOR.main, main: EDITOR.main,
                allies: EDITOR.allies.slice(),
                cards: EDITOR.cards.slice()};
  const r = await post('/api/decks', {id: EDITOR.id, name, deck});
  if (r.ok === false) {
    return toast(String(r.msg || '保存被拒绝'), 'bad');
  }
  MYDECKS = r.decks || [];
  EDITOR.id = (r.deck || {}).id || EDITOR.id;
  renderMyDecks();
  renderDeckPicker();
  if (r.deck && r.deck.id) pickDeck(r.deck.id);
  const bad = (r.deck && r.deck.errors) || [];
  toast(r.deck && r.deck.ok ? '已保存：' + name
    : `已保存「${name}」（还不合法：${bad.slice(0, 2).join('；')}）`,
    r.deck && r.deck.ok ? 'ok' : 'warn');
};

function editDeck(id) {
  const d = MYDECKS.find(x => x.id === id);
  if (!d) return;
  EDITOR = {id: d.id, name: d.name, main: (d.deck || {}).main || EDITOR.main,
            allies: (d.deck || {}).allies || [],
            cards: ((d.deck || {}).cards || []).slice()};
  $('#edName').value = d.name;
  $('#edMain').value = EDITOR.main;
  renderBuilderNations();
  loadEditorPool();
  $('#view-deck').scrollIntoView({behavior: 'smooth'});
}

async function fetchCardsByIds(ids) {
  if (!ids || !ids.length) return [];
  const r = await api('/api/cards?ids=' + encodeURIComponent(ids.join(',')));
  return r.items || [];
}

/* ---------- 视图切换 / 模式 ---------- */
$$('.nav').forEach(b => b.onclick = () => {
  $$('.nav').forEach(x => x.classList.remove('active'));
  $$('.view').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  $('#view-' + b.dataset.view).classList.add('active');
  if (b.dataset.view === 'library') loadLibrary();
  if (b.dataset.view === 'deck') loadCollection();
  if (b.dataset.view === 'collection') { loadProgress(); renderPackOdds(); }
  if (b.dataset.view === 'newbie') loadNewbie();
});
$$('.modebtn').forEach(b => b.onclick = () => {
  $$('.modebtn').forEach(x => x.classList.remove('active'));
  b.classList.add('active');
  MODE = b.dataset.mode;
  renderBrief();
});

/* ========================================================== 匹配 */
$('#btnMatch').onclick = async () => {
  if (!CUR_DECK) {
    const el = $('#dkSum');
    el.textContent = '请先在上方选择一个卡组（或去军械库组一套）';
    el.style.color = 'var(--red)';
    return;
  }
  go('match');
  startMatch();
};
$('#btnMatchCancel').onclick = () => { stopMatch(); go('lobby'); };

function startMatch() {
  $('#matchTitle').textContent = '正在搜索对手…';
  $('#matchMode').textContent = MODE === 'ai' ? '人机训练' : '模拟排位 · 权重分房';
  $('#vsStage').hidden = true;
  $('.radar-stage').style.display = '';
  const myN = natByCode(PICK.main);
  $('#matchBr').textContent = myN ? 'W1.0 ~ W5.0' : '—';
  MATCH.t0 = Date.now();
  clearInterval(MATCH.timer);
  MATCH.timer = setInterval(() => {
    const s = Math.floor((Date.now() - MATCH.t0) / 1000);
    $('#matchTimer').textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
  }, 250);
  const tips = ['正在比对权重分房与卡组强度…', '正在筛除超时未准备的指挥官…', '已锁定候选战场，等待双方就绪…'];
  let ti = 0;
  const tipTimer = setInterval(() => { $('#matchTips').textContent = tips[++ti % tips.length]; }, 1100);
  $('#matchQueue').textContent = 180 + Math.floor(Math.random() * 2000);

  post('/api/match/find', {mode: MODE, deck: CUR_DECK}).then(r => {
    clearInterval(MATCH.timer); clearInterval(tipTimer);
    if (!r.ok) { $('#matchTitle').textContent = '匹配失败：' + (r.msg || '未知错误'); return; }
    OPP = r.opponent; BID = r.id; STATE = r.state; SEL = null; LAST_FOE = r.my;
    if (r.deck_notes && r.deck_notes.length) {
      toast('卡组已按同名上限自动修正：' + r.deck_notes.slice(0, 2).join('；'), 'warn');
    }
    $('#matchQueue').textContent = r.queue_size;
    $('#matchTitle').textContent = '已找到对手！';
    $('#matchTips').textContent = `匹配耗时 ${r.queue_time}s · 你的权重分房 BR ${r.my.br}`;
    $('.radar-stage').style.display = 'none';
    $('#vsStage').hidden = false;
    const me = natByCode(PICK.main);
    $('#vsMeFlag').textContent = me ? me.short[0] : '指';
    $('#vsMeFlag').style.setProperty('--nc', me ? me.color : '#3b82f6');
    $('#vsMeName').textContent = '指挥官 · ' + (PROFILE.user || 'commander');
    $('#vsMeSub').textContent = `${me ? me.name : ''} · BR ${r.my.br}`;
    $('#vsFoeFlag').textContent = OPP.nation_short[0];
    $('#vsFoeFlag').style.setProperty('--nc', OPP.color);
    $('#vsFoeName').textContent = OPP.name;
    $('#vsFoeSub').textContent = `${OPP.nation} · ${OPP.rank} ${OPP.rank_icon} · BR ${OPP.br}`;
  });
}
function stopMatch() { clearInterval(MATCH.timer); }
$('#btnEnterBattle').onclick = () => go('battle');

/* ========================================================== 对战 */
function cardHtml(c, opt = {}) {
  const isHq = c.kind === 'hq';
  const kws = (c.keywords || []).map(k => `<span class="kw">${esc(kwName(k))}${(c.params && c.params[k]) ? ' ' + c.params[k] : ''}</span>`).join('');
  // 光环赋予的关键词（来自友方持续效果，非本体自带）用不同色区分
  const akws = (c.aura_keywords || []).map(k => `<span class="kw kw-aura" title="光环赋予">${esc(kwName(k))}</span>`).join('');
  const cls = ['card', 'r-' + (c.rarity || 'standard')];
  if (isHq) cls.push('hq');
  if (opt.small) cls.push('sm');
  if (opt.detail) cls.push('detail');
  if (opt.extraCls) cls.push(opt.extraCls);
  if (opt.smoke) cls.push('smoke');
  if (opt.suppressed) cls.push('suppressed');
  if (opt.inhibited) cls.push('inhibited');
  // 指挥点槽类效果高亮（俗称「跳费 / 炸槽」，卡面已展开写完整描述，不再是词条徽标）
  const txt = c.text || '';
  const isRamp = txt.includes('你的指挥点上限永久 +');
  const isBreak = txt.includes('摧毁敌方') && txt.includes('指挥点槽');
  const isAura = !!c.aura_text;
  if (isRamp) cls.push('ramp');
  if (isBreak) cls.push('brk');
  if (isAura) cls.push('aura');
  const stats = isHq
    ? `<div class="stats"><span class="hp">🏛 ${c.hp}</span></div>`
    : `<div class="stats"><span class="at">⚔ ${c.atk}</span><span class="hp">❤ ${c.hp}${c.max_hp && c.max_hp !== c.hp ? '/' + c.max_hp : ''}</span></div>`;
  const cost = opt.cost != null ? opt.cost
    : (c.eff_cost != null ? c.eff_cost : c.cost);
  // 手牌花费被光环抬高时（如「友方非伊希维亚卡 +2 花费」）标出原价
  const costUp = c.cost_mod > 0 && c.eff_cost != null;
  return `<div class="${cls.join(' ')}" ${opt.attrs || ''} title="${esc(c.text || '')}">
    ${cost != null ? `<div class="cost${costUp ? ' cost-up' : ''}">${cost}</div>` : ''}
    ${!isHq && c.op_cost ? `<div class="op">动${c.op_cost}</div>` : ''}
    <div class="cname">${esc(c.name)}</div>
    <div class="ctype">${isHq ? '总部' : (c.unit_type_name || '')} ${!isHq && c.unit_type ? utIcon(c.unit_type) : ''}${opt.smoke ? ' 🌫' : ''}${opt.suppressed ? ' ⛔' : ''}${opt.inhibited ? ' ⮿' : ''}</div>
    ${stats}
    ${(kws || akws) ? `<div class="kws">${kws}${akws}</div>` : ''}
    ${c.aura_text ? `<div class="aura">◎ ${esc(c.aura_text)}</div>` : ''}
    ${c.vanilla ? '<div class="vanbadge">白板 · 无关键词无效果</div>' : ''}
    ${opt.detail ? `<div class="ctext">${esc(c.text || '')}</div>` : ''}
    ${c.rarity && !isHq ? `<div class="rbadge">${RAR[c.rarity]}${c.weight != null ? ' · W' + c.weight : ''}${opt.detail && c.tier ? ' · ' + ({main: '主国', ally: '盟国'}[c.tier] || '') : ''}</div>` : ''}
    ${opt.detail ? `<div class="cfoot">${opt.foot || ''}</div>` : ''}
  </div>`;
}
function kwName(k) { const m = (BOOT?.keywords || []).find(x => x.key === k); return m ? m.name : k; }
function kwDesc(k) { const m = (BOOT?.keywords || []).find(x => x.key === k); return m ? m.desc : ''; }

/* ========================================================== 卡牌详情弹层 */
function openCardInfo(c) {
  const box = $('#cardModalBody');
  if (!box || !c) return;
  const nat = natByCode(c.country) || {};
  const isUnit = c.kind === 'unit', isOrder = c.kind === 'order', isCounter = c.kind === 'countermeasure';
  const kindName = isUnit ? '单位' : isOrder ? '指令' : isCounter ? '反制' : '总部';
  const kws = (c.keywords || []).map(k =>
    `<span class="kw">${esc(kwName(k))}${(c.params && c.params[k]) ? ' ' + esc(c.params[k]) : ''}</span>`).join('');
  const kwRows = (c.keywords || []).map(k =>
    `<li><b>${esc(kwName(k))}</b>　${esc(kwDesc(k))}</li>`).join('');
  const trig = abilityWords(c.text);
  const cap = capOf(c);
  const owned = c.owned != null ? c.owned : '—';
  box.innerHTML = `
    <div class="cm-head">
      <div class="cm-name">${esc(c.name)}</div>
      <div class="cm-tags">
        <span class="cmtag r-${c.rarity}">${RAR[c.rarity] || '—'}</span>
        <span class="cmtag">权重 ${c.weight}</span>
        <span class="cmtag">${esc(nat.name || c.country || '')}${c.tier ? ' · ' + ({main: '主国', ally: '盟国'}[c.tier] || '') : ''}</span>
        <span class="cmtag">${kindName}${c.unit_type_name ? ' · ' + esc(c.unit_type_name) : ''}</span>
        <span class="cmtag cap">卡组上限 ${cap} 张</span>
        <span class="cmtag">持有 ${owned}</span>
      </div>
    </div>
    <div class="cm-stats">
      ${c.cost != null ? `<div><span>费用</span><b>${c.cost}</b></div>` : ''}
      ${isUnit && c.op_cost ? `<div><span>行动费</span><b>${c.op_cost}</b></div>` : ''}
      ${isUnit ? `<div><span>攻击</span><b class="at">${c.atk}</b></div>
                   <div><span>防御</span><b class="hp">${c.hp}</b></div>` : ''}
      ${c.kind === 'hq' ? `<div><span>总部防御</span><b>${c.hp}</b></div>` : ''}
    </div>
    ${trig.length ? `<div class="cm-sec"><h5>效果触发词</h5><div class="cm-chips">${trig.map(t => `<span class="cmtag trig">${esc(t)}</span>`).join('')}</div></div>` : ''}
    <div class="cm-sec"><h5>卡面效果</h5><p class="cm-text">${esc(c.text || '（无效果）')}</p></div>
    ${kws ? `<div class="cm-sec"><h5>词条</h5><div class="cm-chips">${kws}</div><ul class="cm-kwlist">${kwRows}</ul></div>` : ''}
    ${c.aura_text ? `<div class="cm-sec"><h5>光环</h5><p class="cm-text aura-t">${esc(c.aura_text)}</p></div>` : ''}
  `;
  $('#cardModal').hidden = false;
}
$('#cardModalX').onclick = () => { $('#cardModal').hidden = true; };
$('#cardModal').onclick = (e) => { if (e.target.id === 'cardModal') $('#cardModal').hidden = true; };
/* 卡库 / 收藏 / 卡组详情：点卡面看完整信息（对战里的卡面不绑，避免抢操作的点击） */
function bindCardInfo(sel, items) {
  const map = {};
  (items || []).forEach(c => { if (c && c.id) map[c.id] = c; });
  $$(sel + ' .card').forEach(el => {
    el.style.cursor = 'pointer';
    el.onclick = () => { const c = map[el.dataset.id]; if (c) openCardInfo(c); };
  });
}
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !$('#cardModal').hidden) $('#cardModal').hidden = true;
  if (e.key === 'Escape' && !$('#discardModal').hidden) $('#discardModal').hidden = true;
});

/* 弃牌堆：双方公开可见。点敌我「弃牌 N」打开对应玩家的弃牌堆 */
function openDiscard(side) {
  const box = $('#discardModalBody');
  if (!box || !STATE) return;
  const list = (side === 'foe' ? STATE.foe.discard : STATE.me.discard) || [];
  const who = side === 'foe' ? (OPP?.name || '对手') : '我方';
  const cards = list.map((c, i) => {
    const stats = c.kind === 'unit' ? `　⚔${c.atk} ❤${c.hp}` : '';
    return `<div class="discard-row" data-i="${i}">
      <div class="discard-row-top"><b>${esc(c.name || '?')}</b>
        <span class="muted tiny">${esc(c.country_name || '')} · ${esc(c.kind_name || '')}${stats} · 费 ${c.cost ?? '—'}</span></div>
      <div class="muted tiny discard-txt">${esc(c.text || '')}</div>
    </div>`;
  }).join('');
  box.innerHTML = `<h3>${esc(who)}的弃牌堆 <span class="muted">（${list.length} 张，双方公开可见）</span></h3>
    ${list.length ? `<div class="discard-list">${cards}</div>`
                  : '<p class="muted">目前没有弃牌。</p>'}`;
  $('#discardModal').hidden = false;
}
function bindDiscardBtns() {
  if ($('#btnMeDiscard')) $('#btnMeDiscard').onclick = () => openDiscard('me');
  if ($('#btnFoeDiscard')) $('#btnFoeDiscard').onclick = () => openDiscard('foe');
  if ($('#discardModalX')) $('#discardModalX').onclick = () => { $('#discardModal').hidden = true; };
  if ($('#discardModal')) $('#discardModal').onclick = (e) => {
    if (e.target.id === 'discardModal') $('#discardModal').hidden = true;
  };
}
bindDiscardBtns();
/* 从卡面文本里认出效果触发词（「亡计：…」这种前缀），它们不是词条 */
function abilityWords(txt) {
  const s = txt || '';
  return (BOOT?.abilities || []).filter(a => s.includes(a.name + '：')).map(a => a.name);
}
function utIcon(t) { const m = (BOOT?.unit_types || []).find(x => x.key === t); return m ? (m.icon || '') : ''; }

function renderBoard() {
  const s = STATE; if (!s) return;
  for (const i of [0, 1, 2]) {
    $('#line' + i).innerHTML = s.lines[i].map((u, slot) => {
      if (!u) return `<div class="slot" data-line="${i}" data-slot="${slot}"></div>`;
      let cls = 'slot';
      const mine = u.owner === 0 && !u.is_hq;
      if (mine && SEL === u.uid) cls += ' selected';
      const isTg = SEL && (STATE.targets[SEL] || []).some(t => t.is_hq ? (u.is_hq && u.owner === 1) : t.uid === u.uid);
      if (isTg) cls += ' target';
      // 指向阶段：可指的单位高亮，其余半透明
      if (STATE.pending) {
        cls += STATE.pending.candidates.includes(u.uid) ? ' pickable' : ' dimmed';
      }
      const attrs = `data-line="${i}" data-slot="${slot}" ${u.uid ? 'data-uid="' + u.uid + '"' : ''} ${u.is_hq ? 'data-hq="' + u.owner + '"' : ''}`;
      return `<div class="${cls}" ${attrs}>${cardHtml(u, {smoke: u.smokescreen, suppressed: u.suppressed, inhibited: u.inhibited})}</div>`;
    }).join('');
  }
  const foeN = OPP || {};
  $('#btFoeFlag').textContent = (foeN.nation_short || '敌')[0];
  $('#btFoeFlag').style.setProperty('--nc', foeN.color || '#ef4444');
  $('#btFoeName').textContent = foeN.name || '敌方指挥官';
  $('#btFoeSub').textContent = `${foeN.nation || ''} · ${foeN.rank || ''} · BR ${foeN.br || '—'}`;
  $('#btFoeHp').textContent = s.foe.hp;
  $('#btFoeHpBar').style.width = Math.min(100, s.foe.hp / 20 * 100) + '%';
  $('#foeKr').textContent = `${s.foe.kredits}/${s.foe.kredit_max}`;
  $('#foeHand').textContent = s.foe.hand;
  $('#foeDeck').textContent = s.foe.deck;
  if ($('#foeDiscard')) $('#foeDiscard').textContent = (s.foe.discard || []).length;
  if ($('#meDiscard')) $('#meDiscard').textContent = (s.me.discard || []).length;
  $('#meHp').textContent = s.me.hp;
  $('#btMeHpBar').style.width = Math.min(100, s.me.hp / 20 * 100) + '%';
  $('#meKr').textContent = `${s.me.kredits}/${s.me.kredit_max}`;
  $('#meDeck').textContent = s.me.deck;
  $('#frontCtrl').textContent = s.frontline_controller == null ? '（中立）'
    : (s.frontline_controller === 0 ? '— 我方控制' : '— 敌方控制');
  $('#turnInfo').textContent = `第 ${s.turn} 回合 · ${s.current === 0 ? '我方行动' : '敌方行动'}`;

  $('#hand').innerHTML = s.me.hand.length
    ? s.me.hand.map(h => cardHtml(h, {attrs: `data-hand="${h.i}"`,
        small: false})).join('')
    : '<span class="muted">手牌为空</span>';
  $$('#hand .card').forEach(el => {
    const i = +el.dataset.hand;
    const c = s.me.hand.find(h => h.i === i);
    if (c && (c.eff_cost != null ? c.eff_cost : c.cost) > s.me.kredits)
      el.classList.add('unplayable');
    el.onclick = async () => {
      if (STATE.winner != null || STATE.current !== 0) return;
      if (STATE.pending) return;   // 先点完指向目标
      const cc = STATE.me.hand.find(h => h.i === i);
      if (!cc) return;
      let choice;
      if ((cc.choices || []).length) {
        choice = await chooseMode(cc);
        if (choice === null) return;
      }
      await act({type: cc.kind === 'countermeasure' ? 'counter' : 'deploy', i, choice});
    };
  });

  $('#log').innerHTML = s.log.slice().reverse().map(l => `<div>${esc(l.text)}</div>`).join('');

  // 选中信息 + 推进前线
  const sel = SEL ? findUnit(SEL) : null;
  const adv = $('#btnAdvance');
  if (sel && sel.can_move && sel.line === 0) {
    adv.hidden = false;
    adv.textContent = `▲ 推进前线（动 ${sel.op_cost || 1}）`;
  } else adv.hidden = true;
  $('#selInfo').innerHTML = sel
    ? `<div><b>${esc(sel.name)}</b></div>
       <div>⚔ ${sel.atk} / ❤ ${sel.hp}${sel.max_hp !== sel.hp ? '/' + sel.max_hp : ''}</div>
       <div>${esc(sel.unit_type_name || '')} · ${(sel.keywords || []).map(kwName).join('、') || '无词条'}${
         (sel.aura_keywords || []).length ? ` <span class="kw kw-aura">光环赋予：${(sel.aura_keywords || []).map(kwName).join('、')}</span>` : ''}</div>
       ${(() => { const aw = abilityWords(sel.text || sel.effects_text); return aw.length
         ? `<div class="tiny">效果触发词：${aw.join('、')}</div>` : ''; })()}
       <div>可攻击目标 ${(STATE.targets[SEL] || []).length} 个 · 行动费 ${sel.op_cost || 0}</div>
       ${sel.aura_text ? `<div class="fx aura">◎ 光环：${esc(sel.aura_text)}</div>` : ''}
       ${sel.effects_text ? `<div class="fx">${esc(sel.effects_text)}</div>` : ''}`
    : '<span class="muted tiny">点击我方单位查看</span>';

  if (s.winner != null) {
    $('#hint').innerHTML = `<div class="winbanner">${s.winner === 0 ? '★ 胜利：敌方总部被摧毁' : '总部失守…'}</div>`;
  } else if (s.pending) {
    $('#hint').innerHTML = `<div class="pickbar">◎ ${esc(s.pending.prompt)}
      <span class="muted tiny">（${esc(s.pending.card)} · 点高亮单位${s.pending.remain > 1 ? '，还需 ' + (s.pending.remain - 1) + ' 个' : ''}）</span></div>`;
  } else {
    $('#hint').textContent = SEL ? '已选中单位：点击红色高亮目标发起攻击；再点一次自己取消。'
      : '点击手牌部署到我方支援阵线；点击我方单位选择攻击目标。';
  }
  bindBoard();
}

function findUnit(uid) {
  for (const line of STATE.lines) for (const u of line) if (u && u.uid === uid) return u;
  return null;
}

function bindBoard() {
  $$('#line0 .slot, #line1 .slot, #line2 .slot').forEach(el => el.onclick = async () => {
    if (STATE.winner != null || STATE.current !== 0) return;
    const uid = el.dataset.uid ? +el.dataset.uid : null;
    const line = +el.dataset.line, slot = +el.dataset.slot;
    const u = STATE.lines[line][slot];
    // 指向阶段：只能点高亮的候选，点完立刻结算
    if (STATE.pending) {
      if (uid != null && STATE.pending.candidates.includes(uid)) {
        await act({type: 'target', uid});
      }
      return;
    }
    if (uid && u && u.owner === 0 && !u.is_hq) {
      SEL = (SEL === u.uid) ? null : u.uid; renderBoard(); return;
    }
    if (SEL && el.classList.contains('target')) {
      const isHq = el.dataset.hq === '1';
      await act({type: 'attack', uid: SEL, target_uid: isHq ? null : uid, target_hq: isHq});
      SEL = null; return;
    }
    if (SEL && uid == null) { SEL = null; renderBoard(); }
  });
}

/* 抉择卡：打出前弹出模式选择，返回序号；取消返回 null */
function chooseMode(card) {
  return new Promise(resolve => {
    const mask = document.createElement('div');
    mask.className = 'choice-mask';
    mask.innerHTML = `<div class="choice-box">
      <h4>抉择</h4>
      <p class="muted">${esc(card.name)}</p>
      <div class="choice-opts">${(card.choices || []).map((t, i) =>
        `<button data-i="${i}">${esc(t)}</button>`).join('')}</div>
      <button class="choice-cancel" data-i="-1">取消</button>
    </div>`;
    document.body.appendChild(mask);
    mask.onclick = (e) => {
      const btn = e.target.closest('button');
      if (!btn) return;
      const i = +btn.dataset.i;
      mask.remove();
      resolve(i < 0 ? null : i);
    };
  });
}

async function act(body) {
  const r = await post(`/api/battle/${BID}/action`, body);
  if (!r.ok && r.msg) $('#hint').textContent = '✗ ' + r.msg;
  if (r.state) STATE = r.state;
  renderBoard();
  if (STATE.winner != null) await finishBattle(STATE.winner === 0);
}

async function finishBattle(won) {
  const st = await post(`/api/battle/${BID}/settle`, {});
  FEED.unshift({win: won, text: `对战 ${OPP ? OPP.nation_short : '敌'} · 研发点 +${st.rp} ${CUR} +${st.coins}`});
  $('#rsBanner').textContent = won ? '胜 利' : '失 败';
  $('#rsBanner').className = 'result-banner ' + (won ? 'win' : 'lose');
  $('#rsSub').textContent = won ? '敌方总部被摧毁' : '我方总部失守';
  $('#rsRp').textContent = '+' + st.rp;
  $('#rsCoin').textContent = '+' + st.coins;
  $('#rsUnlock').textContent = 'W' + Number(st.unlocked_weight).toFixed(1);
  $('#rsNext').textContent = st.next && st.next.weight ? `W${st.next.weight.toFixed(1)}（还需 ${st.next.remain}）` : '已全解锁';
  go('result');
}

$('#btnEnd').onclick = () => { if (STATE && STATE.current === 0 && STATE.winner == null && !STATE.pending) act({type: 'end'}); };
$('#btnAdvance').onclick = () => { if (SEL) act({type: 'move', uid: SEL}); };
$('#btnSurrender').onclick = async () => { if (STATE && STATE.winner == null) await finishBattle(false); };
$('#btnAgain').onclick = () => { go('match'); startMatch(); };
$('#btnBackLobby').onclick = () => go('lobby');
document.addEventListener('keydown', (e) => {
  if (!$('#scr-battle').classList.contains('active')) return;
  if (e.code === 'Space') { e.preventDefault(); $('#btnEnd').click(); }
  if (e.code === 'Escape') { SEL = null; renderBoard(); }
});

/* ========================================================== 卡库 */
async function loadLibrary() {
  const q = new URLSearchParams({
    q: $('#fQ').value, country: $('#fCountry').value, tier: $('#fTier').value,
    rarity: $('#fRarity').value, kind: $('#fKind').value, weight: $('#fWeight').value,
    page: LIB.page, size: LIB.size,
  });
  const r = await api('/api/cards?' + q);
  $('#libCount').textContent = `共 ${r.total} 张 · 第 ${r.page} / ${Math.max(1, Math.ceil(r.total / r.size))} 页`;
  $('#libGrid').innerHTML = r.items.map(c => cardHtml(c, {attrs: `data-id="${c.id}"`}).replace(/<div class="rbadge">.*?<\/div>/,
    `<div class="rbadge">${RAR[c.rarity]} · W${c.weight} · 持有 ${c.owned}</div>`)).join('') || '<span class="muted">无结果</span>';
  bindCardInfo('#libGrid', r.items);
}
['#fTier', '#fCountry', '#fWeight', '#fRarity', '#fKind'].forEach(s => $(s).onchange = () => { LIB.page = 1; loadLibrary(); });
$('#fQ').oninput = () => { LIB.page = 1; loadLibrary(); };
$('#prevPage').onclick = () => { LIB.page = Math.max(1, LIB.page - 1); loadLibrary(); };
$('#nextPage').onclick = () => { LIB.page += 1; loadLibrary(); };

/* ========================================================== 军械库 · 我的收藏 */
async function loadCollection() {
  const q = new URLSearchParams({
    q: $('#cQ').value, country: $('#cCountry').value, tier: $('#cTier').value,
    rarity: $('#cRarity').value, kind: $('#cKind').value, weight: $('#cWeight').value,
    size: 300, page: 1,
  });
  const r = await api('/api/collection?' + q);
  $('#colCount').textContent = `持有 ${r.kinds} 种 · 共 ${r.copies} 张${r.total > r.items.length ? `（显示前 ${r.items.length} 种）` : ''}`;
  $('#colGrid').innerHTML = r.items.map(c => cardHtml(c, {attrs: `data-id="${c.id}"`}).replace(/<div class="rbadge">.*?<\/div>/,
    `<div class="rbadge">持有 ×${c.copies} / 上限 ${capOf(c)}</div>`)).join('')
    || '<span class="muted">还没有卡牌，去「后勤补给」开一包吧。</span>';
  bindCardInfo('#colGrid', r.items.map(c => ({...c, owned: c.copies})));
}
['#cTier', '#cCountry', '#cWeight', '#cRarity', '#cKind'].forEach(s => $(s).onchange = () => loadCollection());
$('#cQ').oninput = () => loadCollection();

/* ========================================================== 后勤补给 */
async function loadProgress() {
  const p = await api('/api/profile');
  PROFILE = p;
  updateHud();
  $('#pCoin').textContent = p.currency;
  $('#pScrap').textContent = p.scrap;
  const th = BOOT.research.thresholds;
  $('#rpList').innerHTML = nationsOf('main').map(n => {
    const have = p.rp[n.code] || 0;
    const unlocked = p.unlocked[n.code] || 1.0;
    const nextW = BOOT.weights.find(w => w > unlocked);
    const need = nextW ? th[nextW] : null;
    const pct = need ? Math.min(100, Math.round(have / need * 100)) : 100;
    return `<div class="rp-item"><b>${esc(n.name)}</b>　研发点 ${have}
      ${nextW ? `　→ 解锁权重 ${nextW.toFixed(1)} 还需 ${Math.max(0, need - have)}` : '　（已全解锁）'}
      <div class="bar"><i style="width:${pct}%"></i></div></div>`;
  }).join('');
  const c = p.progress;
  $('#colProgress').innerHTML = `<div style="margin-bottom:8px">总收藏 <b>${c.have}</b> / ${c.total} 张（${c.percent}%）</div>` +
    Object.entries(c.by_weight).map(([w, v]) =>
      `<div class="rp-item">权重 ${w}：${v.have}/${v.total}<div class="bar"><i style="width:${Math.round(v.have / v.total * 100)}%"></i></div></div>`).join('');
}
/* ========================================================== 新手任务 */
let NEWBIE = null;
async function loadNewbie() {
  try { NEWBIE = await api('/api/newbie'); } catch (e) { return; }
  const nav = $('#navNewbie');
  if (!nav) return;
  // 完成/跳过后不再显示新手任务入口
  nav.hidden = !!(NEWBIE.done || NEWBIE.skipped);
  renderNewbie();
}
function renderNewbie() {
  if (!NEWBIE) return;
  const tasks = (NEWBIE.tasks || []).map((t, i) => {
    const icon = t.state === 'done' ? '✓' : t.state === 'active' ? '▶' : '🔒';
    const cls = t.state === 'done' ? 'ok' : t.state === 'active' ? 'cur' : 'lk';
    return `<div class="nb-task ${cls}">
      <div class="nb-day">第 ${t.day} 天 <span class="nb-ico">${icon}</span></div>
      <div class="nb-body"><b>${esc(t.title)}</b><span class="muted">${esc(t.desc)}</span></div>
    </div>`;
  }).join('');
  $('#newbieTasks').innerHTML = `<div class="nb-list">${tasks}</div>`;
  const panel = $('#newbieRewardPanel');
  if (NEWBIE.ready && !NEWBIE.done) {
    panel.hidden = false;
    $('#newbieStarters').innerHTML = (NEWBIE.starters || []).map(d => `
      <div class="starter-card" data-key="${esc(d.key)}">
        <div class="starter-name">${esc(d.name)}</div>
        <div class="starter-style">${esc(d.style)}</div>
        <div class="starter-desc muted tiny">${esc(d.desc)}</div>
        <div class="starter-foot"><span class="muted tiny">${esc(natByCode(d.main)?.name || d.main)} · ${d.cards} 张</span>
          <button class="btn btn-primary tiny" data-claim="${esc(d.key)}">领取卡组</button></div>
      </div>`).join('');
    $$('#newbieStarters [data-claim]').forEach(btn => {
      btn.onclick = async () => {
        if (!confirm('确定领取这套卡组吗？领取后新手任务将结束，且无法更改。')) return;
        const r = await post('/api/newbie/claim', {key: btn.dataset.claim});
        if (!r.ok) { alert(r.msg || '领取失败'); return; }
        toast(r.msg || '领取成功');
        await loadNewbie();
        if ($('#navNewbie').hidden) {
          $$('.nav').forEach(x => x.classList.remove('active'));
          $$('.view').forEach(x => x.classList.remove('active'));
          const home = document.querySelector('.nav[data-view="home"]');
          if (home) home.classList.add('active');
          $('#view-home').classList.add('active');
        }
        refreshLobby();
      };
    });
  } else {
    panel.hidden = true;
  }
}

function renderPackOdds() {
  const P = BOOT.pack;
  if (!P) return;
  const rows = Object.entries(P.odds).map(([w, o]) =>
    `<tr><td><b>权重 ${w}</b></td>${['elite', 'special', 'limited', 'standard']
      .map(k => `<td>${(o[k] * 100).toFixed(0)}%</td>`).join('')}</tr>`).join('');
  $('#packOdds').innerHTML = `
    <table>
      <tr><th>卡包</th><th>精英</th><th>特殊</th><th>优秀</th><th>普通</th></tr>
      ${rows}
    </table>
    <div class="muted tiny" style="margin-top:8px;line-height:1.8">
      · 每包 <b>${P.size}</b> 张，精英每张 <b>${P.elite_pct}%</b>
        → 每包至少出 1 张精英的概率约 <b>${P.pack_with_elite_pct}%</b>（约 7 包一张）<br>
      · 第 <b>${P.pity.index}</b> 张保底：若前 ${P.pity.index - 1} 张没有「${P.pity.rarities.join(' / ')}」，强制补一张<br>
      · 重复规则：某张卡未达同名上限前<b>仍会重复出现</b>（同一包也可能重复）；
        达到上限（精英1 / 特殊2 / 优秀3 / 普通4）后<b>不再进入候选池</b>；
        若该稀有度已全满，开到即自动分解为军械资源<br>
      · 价格：通用包 <b>${P.price}</b> ${CUR} · 国家包 <b>${P.nation_price}</b> ${CUR}
    </div>`;
}

$('#btnOpen').onclick = async () => {
  const r = await post('/api/pack/open', {weight: parseFloat($('#pWeight').value), nation: $('#pNation').value || null});
  if (!r.ok) { $('#packResult').innerHTML = `<span class="muted">${esc(r.msg)}</span>`; return; }
  $('#packResult').innerHTML = r.cards.map(x => cardHtml(x.card).replace(/<div class="rbadge">.*?<\/div>/,
    `<div class="rbadge">${RAR[x.card.rarity]}${x.dup ? ' · 重复 +' + x.scrap : ''}</div>`)).join('');
  loadProgress();
};

/* ========================================================== 规则 */
function fightPanel(t) {
  if (!t) return '';
  const pts = (t.points || []).map(p => `<li>${esc(p)}</li>`).join('');
  return `<div class="panel">
    <h4>术语：「${esc(t.name)}」＝ ${esc(t.short)}</h4>
    <p>${esc(t.desc)}</p>
    <ul class="muted">${pts}</ul>
    <p class="muted">${esc(t.note || '')}</p>
  </div>`;
}

function timingPanel(t) {
  if (!t) return '';
  const order = (t.order || []).map(s => {
    const hi = s.indexOf('【回合') >= 0 ? ' class="hi"' : '';
    return `<li${hi}>${esc(s)}</li>`;
  }).join('');
  const side = (x) => !x ? '' : `<div class="timing-card">
      <h5>${esc(x.name)} <span class="muted">＝ ${esc(x.at)}</span></h5>
      <p class="muted">${esc(x.owner || '')}</p>
      <ul class="muted">${(x.points || []).map(p => `<li>${esc(p)}</li>`).join('')}</ul>
    </div>`;
  return `<div class="panel">
    <h4>时点：「${esc(t.name)}」＝ ${esc(t.short)}</h4>
    <p>${esc(t.desc)}</p>
    <ol class="timing-order">${order}</ol>
    <div class="timing-grid">${side(t.turn_end)}${side(t.turn_start)}</div>
  </div>`;
}

function renderRules() {
  const ut = BOOT.unit_types.map(u => `<tr><td>${u.icon || ''} <b>${u.name}</b></td><td>${esc(u.desc)}</td></tr>`).join('');
  const kw = BOOT.keywords.map(k => `<tr><td><b>${k.name}</b></td><td>${esc(k.desc)}</td></tr>`).join('');
  const nat = BOOT.nations.map(n => `<tr><td>${esc(n.name)}</td><td>${n.tier_name}</td><td>${n.cards}</td>
    <td>${n.rarity.elite}:${n.rarity.special}:${n.rarity.limited}:${n.rarity.standard}</td><td>${esc(n.style)}</td></tr>`).join('');
  $('#rulesBox').innerHTML = `
  <div class="panel">
    <h4>稀有度与同名上限</h4>
    <table><tr><th>稀有度</th><th>同名卡上限</th></tr>
    ${BOOT.rarities.slice().sort((a, b) => b.rank - a.rank).map(r => `<tr><td>${r.name}</td><td>${r.max_copies} 张</td></tr>`).join('')}</table>
    <p class="muted">每个主国的每个权重都有：1 精英 / 2 特殊 / 3 优秀 / 4 普通（10 张 × 5 权重 = 50 张）。</p>
  </div>
  <div class="panel">
    <h4>国家分级</h4>
    <table><tr><th>国家</th><th>分级</th><th>卡数</th><th>精英:特殊:优秀:普通</th><th>风格</th></tr>${nat}</table>
    <p class="muted">盟国每权重 5 张（0:1:1~2:3~2），共 25 张。</p>
  </div>
  <div class="panel">
    <h4>卡组规则</h4>
    <p>1 个主国（必选）+ 最多 2 个盟国。主国 ≥ ${BOOT.deck_rules.main_min} 张，
       盟国 ≤ ${BOOT.deck_rules.ally_max} 张，合计 ${BOOT.deck_rules.size} 张，
       另带 1 张主国总部（${BOOT.deck_rules.hq_defense} 防）。</p>
  </div>
  <div class="panel">
    <h4>单位类型（KARDS 五类 + ★直升机）</h4>
    <table><tr><th>类型</th><th>规则</th></tr>${ut}</table>
  </div>
  <div class="panel">
    <h4>词条（${BOOT.keywords.length} 个，静态常驻）</h4>
    <table><tr><th>词条</th><th>说明</th></tr>${kw}</table>
    <p class="muted">词条只包含这类「单位自带、一直生效」的标签，写在卡面词条徽标行里。</p>
  </div>
  <div class="panel">
    <h4>效果触发词（不是词条）</h4>
    <p class="muted">「部署 / 亡计 / 抽取 / 抉择」这一批不是词条，它们是<b>效果的前缀</b>：
       卡面写成「触发词：具体效果」，和「部署：抽 1 张牌」完全同构。它们不占词条位，
       也不吃「战斗无视词条」这类豁免——因为效果照常结算。</p>
    <div class="ability-grid">${(BOOT.abilities || []).map(a =>
      `<div class="ability-item"><b>${esc(a.name)}</b><span>${esc(a.desc)}</span></div>`).join('')}</div>
  </div>
  ${timingPanel(BOOT.turn_timing)}
  ${fightPanel(BOOT.target_term)}
  ${fightPanel(BOOT.inhibit_term)}
  ${fightPanel(BOOT.frontline_term)}
  ${fightPanel(BOOT.retreat_term)}
  ${fightPanel(BOOT.fight_term)}
  <div class="panel">
    <h4>研发点（战雷式）</h4>
    <table><tr><th>权重</th><th>解锁所需累计研发点</th></tr>
      ${BOOT.weights.map(w => `<tr><td>权重 ${w.toFixed(1)} 卡包</td><td>${BOOT.research.thresholds[w]}</td></tr>`).join('')}</table>
    <p class="muted">胜利 ${BOOT.research.rp_win} / 失败 ${BOOT.research.rp_loss}，每消灭一个单位 +${BOOT.research.rp_per_kill}，每点总部伤害 +${BOOT.research.rp_per_hq_damage}。</p>
  </div>
  <div class="panel">
    <h4>指挥点槽（俗称「跳费 / 炸槽」）</h4>
    <table>
      <tr><th>效果</th><th>说明</th></tr>
      <tr><td><b class="gold">扩张指挥点槽</b></td><td>本局你的指挥点上限永久 +1（最高 12），并立即补满至新上限。越早打出越赚。</td></tr>
      <tr><td><b style="color:#e5484d">破坏敌方指挥点槽</b></td><td>敌方的指挥点上限永久 -1~-2，其当前指挥点一并削减；对手下回合开始时只 +1，因此实际损失约等于槽数。</td></tr>
      <tr><td>临时指挥点</td><td>仅本回合生效，回合结束即清零（区别于永久的指挥点槽）。</td></tr>
    </table>
    <p class="muted">「跳费」「炸槽」只是玩家对这两种效果的简称，<b>不是关键词（词条）</b>，卡面上已展开写成完整效果描述。
       出现位置：指令卡两类，以及单位的效果脚本（关键词与效果按稀有度公共池抽取，与单位类型无关）。</p>
  </div>`;
}

/* ========================================================== 启动 */
async function init() {
  // 静态模式：等待浏览器内引擎就绪，并直接以本地账号进入
  if (window.__PY_READY__) {
    try { await window.__PY_READY__; } catch (e) { /* 失败时退回普通模式 */ }
  }
  // 先登录 / 注册，通过后才加载
  const me = await api('/api/auth/me');
  if (window.__STATIC_MODE__ && me && me.ok && me.user) {
    SESSION_USER = me.user;
    go('loading');
    await bootAfterAuth();
    return;
  }
  const hint = $('#authHint');
  if (me.accounts && me.accounts.length) {
    hint.innerHTML = '已有账号：' + me.accounts.map(a => `<b>${esc(a)}</b>`).join('、')
      + '　（预置账号「马蒂厄」密码 2039）';
    $('#authUser').value = me.accounts.includes('马蒂厄') ? '马蒂厄' : me.accounts[0];
    $('#authPwd').value = '2039';
  }
}
init();
