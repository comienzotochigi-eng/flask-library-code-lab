'use strict';
/* Code Lab 画面。サーバーの /api/lesson(解析結果+教材) と /api/trace(実行の記録)だけを使う。 */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opts });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}

let A, L;                      // A: 解析結果 / L: 教材データ
const F = {};                  // path → file
const FUNCS = {};              // path → [{func,start,end,line}]
const ROUTE_BY_ENDPOINT = {};
const S = {
  tab: 'map', records: [], next: 0, selGroup: null, status: null, path: '/auth/',
  sc: 0, ans: {}, mOpen: 'm1', mAns: {}, mapSel: null,
  edgeOn: { import: true, register: true, config: true, render: true, extends: true, include: true, link: false },
  file: '', line: null, mode: 'code', hit: new Set(),
  steps: null, step: 1, hideMoved: false, diffOpen: false, probe: null, probing: false,
};
const ROLE_ORDER = ['app', 'config', 'view', 'model', 'form', 'template', 'static', 'other'];
const EDGE = {
  import: ['import(読み込み)', '#7b8aa8', false], register: ['Blueprintの登録', '#8a4fd6', false], config: ['設定を読む', '#0f9d8a', false],
  render: ['画面を表示', '#d9622b', false], extends: ['親テンプレート', '#1f8a5b', false], include: ['部品の読み込み', '#2aa876', true], link: ['リンク(url_for)', '#d0409a', true],
};

const stepName = (i) => (L.steps[i].name || (i === 0 || L.steps[i].fresh ? '出発点' : 'ステップ' + i));
const role = (p) => (F[p] ? F[p].role : 'other');
let CTX = null;                // いま動いているバージョンのコード情報(今のコード or ステップのコード)
const crole = (p) => (CTX.F[p] ? CTX.F[p].role : 'other');
function makeCtx(a, step) {
  const c = { F: {}, FUNCS: {}, R: {}, step: step || null, routes: a.routes };
  a.files.forEach((f) => (c.F[f.path] = f));
  a.funcs.forEach((f) => (c.FUNCS[f.file] ||= []).push(f));
  a.routes.forEach((r) => (c.R[r.endpoint] = r));
  return c;
}
async function loadCtx(step) {
  if (CTX && CTX.step === (step || null)) return;
  CTX = makeCtx(step ? await api('/api/analysis?step=' + step) : A, step);
  renderQuick();
}
const shortName = (p) => p.replace(/^templates\//, '');
function funcAt(file, line) {
  let best = null;
  for (const f of CTX.FUNCS[file] || []) if (line >= f.start && line <= f.end && (!best || f.end - f.start < best.end - best.start)) best = f;
  return best;
}

/* ============================================================ 起動 */
async function init() {
  const d = await api('/api/lesson');
  A = d.analysis; L = d.lesson;
  $('#lessonTitle').textContent = L.title;
  try {
    const ls = await api('/api/lessons');
    if (ls.lessons.length > 1) {
      $('#lessonTitle').innerHTML = `<select id="lessonSel" title="教材を切り替える">${ls.lessons.map((x) => `<option value="${esc(x.id)}" ${x.id === ls.current ? 'selected' : ''}>${esc(x.title)}</option>`).join('')}</select>`;
      $('#lessonSel').onchange = async (e) => { e.target.disabled = true; await api('/api/lessons/select', { method: 'POST', body: JSON.stringify({ id: e.target.value }) }); location.reload(); };
    }
  } catch (e) { /* 切り替えが無くても使える */ }
  S.path = L.start || '/auth/';
  const pickView = A.files.find((f) => f.role === 'view');
  S.file = L.readFile || (pickView || A.files[0] || {}).path || S.file;
  A.files.forEach((f) => (F[f.path] = f));
  A.funcs.forEach((f) => (FUNCS[f.file] ||= []).push(f));
  A.routes.forEach((r) => (ROUTE_BY_ENDPOINT[r.endpoint] = r));
  CTX = makeCtx(A, null);
  buildFramePane();
  $('#tabs').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setTab(b.dataset.tab); });
  const t = location.hash.slice(1);
  setTab(['map', 'steps', 'run', 'break', 'read'].includes(t) ? t : 'map');
  refreshStatus(); poll();
  setInterval(refreshStatus, 2500);
}

function setTab(t) {
  S.tab = t; location.hash = t;
  $('#body').dataset.tab = t;
  $$('#tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === t));
  ({ map: renderMap, steps: renderSteps, run: renderRun, break: renderBreak, read: renderRead })[t]();
  window.scrollTo(0, 0);
}

/* ============================================================ アプリのフレーム(常駐) */
function buildFramePane() {
  $('#framePane').innerHTML = `
    <div class="fp-head"><span class="dot" id="dot"></span><b id="stateText">起動中…</b><span class="sp"></span>
      <button class="btn sm" id="btnReload">再読み込み</button>
      <button class="btn sm" id="btnReset" title="DBも空に戻して、最初から">最初からやり直す</button></div>
    <div id="mutBanner" class="mut-banner" hidden></div>
    <div class="fp-bar"><span class="host">127.0.0.1:${L.port}</span><input id="pathInput" value="${esc(S.path)}"><button class="btn sm" id="btnGo">開く</button></div>
    <div class="fp-quick" id="quick"></div>
    <div class="fp-frame"><iframe id="appFrame" title="教材アプリ"></iframe><div id="failBox" class="fail" hidden></div></div>
    <div class="fp-foot">${L.demo ? `テストユーザー: <code class="inl">${esc(L.demo.username)}</code> / <code class="inl">${esc(L.demo.password)}</code>
      ` : ''}(この画面は、元のアプリのコピーです。何をしても元のファイルとDBは変わりません)</div>`;
  $('#btnGo').onclick = () => openPath($('#pathInput').value);
  $('#pathInput').onkeydown = (e) => { if (e.key === 'Enter') openPath(e.target.value); };
  $('#btnReload').onclick = () => { const f = $('#appFrame'); if (f.src) f.src = f.src; };
  $('#btnReset').onclick = () => restart(S.status && S.status.mutation, S.status && S.status.step);
  renderQuick();
}
function renderQuick() {
  const q = $('#quick');
  if (!q) return;
  const urls = [...new Set(CTX.routes.filter((r) => r.kind === 'route' && !r.url.includes('<')).map((r) => r.url))];
  q.innerHTML = urls.map((u) => `<button data-p="${esc(u)}">${esc(u)}</button>`).join('');
  $$('button', q).forEach((b) => (b.onclick = () => openPath(b.dataset.p)));
}
const entryPath = () => (CTX.routes.find((r) => r.func === 'login') || CTX.routes.find((r) => r.kind === 'route') || { url: '/' }).url;
function openPath(p) {
  if (!p.startsWith('/')) p = '/' + p;
  S.path = p; $('#pathInput').value = p;
  $('#appFrame').src = `http://127.0.0.1:${L.port}${p}`;
}
function applyStatus(st) {
  const prev = S.status; S.status = st;
  $('#dot').className = 'dot ' + st.state;
  $('#stateText').textContent = { running: '動作中', starting: '起動中…', failed: '起動できませんでした', stopped: '停止中' }[st.state] || st.state;
  const m = st.mutation && L.mutations.find((x) => x.id === st.mutation);
  const mb = $('#mutBanner');
  const stp = st.step && L.steps.find((x) => x.id === st.step);
  mb.hidden = !m && !stp && st.step !== 'work';
  if (st.step === 'work') { mb.innerHTML = `<span>動かしているのは: <b>自分で書いたコード</b></span><button class="btn sm" id="btnUndo">今のコードに戻す</button>`; $('#btnUndo').onclick = () => useVersion(null).then(() => { if (S.tab === 'run') renderRun(); }); }
  if (stp) { mb.innerHTML = `<span>動かしているのは: <b>${esc(stp.label || stp.title)}</b></span><button class="btn sm" id="btnUndo">今のコードに戻す</button>`; $('#btnUndo').onclick = () => useVersion(null).then(() => { if (S.tab === 'run') renderRun(); }); }
  if (CTX && CTX.step !== (st.step || null) && !S.ctxBusy) { S.ctxBusy = true; loadCtx(st.step).then(() => { S.ctxBusy = false; refreshTrace(); }); }
  if (m) { mb.innerHTML = `<span>変更中: <b>${esc(m.title)}</b></span><button class="btn sm" id="btnUndo">元に戻す</button>`; $('#btnUndo').onclick = () => restart(null); }
  const fb = $('#failBox');
  fb.hidden = st.state !== 'failed';
  if (st.state === 'failed') {
    const lines = st.log.trim().split('\n');
    const last = lines.pop();
    fb.innerHTML = `<h3>アプリが起動できませんでした</h3>
      <div class="callout ng"><b>これが、ターミナルに出るエラーです</b>いちばん下の行に、原因が書かれています。下から読むのがコツです。</div>
      <pre>${esc(lines.join('\n'))}\n<span class="last">${esc(last)}</span></pre>`;
  }
  if (st.state === 'running' && (!prev || prev.state !== 'running' || prev.mutation !== st.mutation)) {
    if (!$('#appFrame').getAttribute('src') || (prev && prev.mutation !== st.mutation)) openPath(S.path);
  }
  if (S.tab === 'run' || S.tab === 'break') { const lg = $('#termLog'); if (lg) lg.textContent = st.log.trim(); }
}
async function refreshStatus() { try { applyStatus(await api('/api/sandbox/status')); } catch (e) { /* 待つ */ } }
async function useVersion(stepId) {
  S.sc = 0;
  await loadCtx(stepId);
  S.path = entryPath();
  await restart(null, stepId);
}
async function restart(mutId, stepId) {
  stepId = stepId || null;
  if (!CTX || CTX.step !== stepId) await loadCtx(stepId);
  $('#stateText').textContent = '起動中…'; $('#dot').className = 'dot starting';
  $('#appFrame').src = 'about:blank';
  try {
    const d = await api('/api/sandbox/start', { method: 'POST', body: JSON.stringify({ mutation: mutId || null, step: stepId }) });
    S.records = []; S.next = 0; S.selGroup = null; S.hit = new Set();
    applyStatus(d);
    if (d.state === 'running') openPath(S.path);
    refreshTrace();
    if (S.tab === 'break') renderBreak();
  } catch (e) { alert(e.message); }
}

/* ============================================================ 実行の記録(trace) */
async function poll() {
  try {
    const d = await api(`/api/trace?after=${S.next}`);
    if (d.records.length) { S.records.push(...d.records); S.next = d.next; onNewRecords(); }
    else if (d.next < S.next) { S.records = []; S.next = d.next; refreshTrace(); }
  } catch (e) { /* 待つ */ }
  setTimeout(poll, 900);
}
const pathOf = (u) => (u || '').replace(/^https?:\/\/[^/]+/, '');
function groupsOf(records) {
  const gs = []; let cur = null;
  for (const r of records) {
    const prev = cur && cur.reqs[cur.reqs.length - 1];
    if (cur && prev.location && pathOf(prev.location) === pathOf(r.path)) cur.reqs.push(r);
    else { cur = { id: r.id, reqs: [r] }; gs.push(cur); }
  }
  return gs;
}
function onNewRecords() {
  const gs = groupsOf(S.records);
  S.selGroup = gs.length ? gs[gs.length - 1].id : null;
  refreshTrace();
}
function sqlLabel(t) {
  let m;
  if ((m = /^SELECT .*? FROM (\w+)/i.exec(t))) return 'SELECT ' + m[1];
  if ((m = /^INSERT INTO (\w+)/i.exec(t))) return 'INSERT ' + m[1];
  if ((m = /^UPDATE (\w+)/i.exec(t))) return 'UPDATE ' + m[1];
  if ((m = /^DELETE FROM (\w+)/i.exec(t))) return 'DELETE ' + m[1];
  return t.split(' ')[0];
}
function chipsOf(r) {
  const out = [];
  const push = (c) => { const l = out[out.length - 1]; if (l && l.key === c.key) l.n++; else out.push({ ...c, n: 1 }); };
  for (const e of r.seq) {
    if (e[0] === 'c') { if (!e[2].startsWith('<')) push({ key: 'c' + e[1] + e[2], type: 'fn', file: e[1], name: e[2], line: e[3] }); }
    else if (e[0] === 's') push({ key: 's' + e[1], type: 'sql', text: e[1] });
    else if (e[0] === 't') push({ key: 't' + e[1], type: 'tpl', name: e[1] });
  }
  return out;
}
function execGroups(r) {
  const order = [], map = new Map();
  for (const e of r.seq) {
    if (e[0] !== 'l') continue;
    const fn = funcAt(e[1], e[2]);
    const key = fn ? `${e[1]}:${fn.func}:${fn.start}` : `${e[1]}:?`;
    let g = map.get(key);
    if (!g) { g = { fn, file: e[1], lines: [], seen: new Set() }; map.set(key, g); order.push(g); }
    if (!g.seen.has(e[2])) { g.seen.add(e[2]); g.lines.push(e[2]); }
  }
  return order;
}
function statusClass(s) { return 's' + String(s)[0]; }

function chipHTML(c) {
  if (c.type === 'fn') return `<span class="chip ${CTX.step ? '' : 'x'} role-${crole(c.file)}" data-file="${esc(c.file)}" data-line="${c.line}" title="クリックでコードを開く"><b>${esc(c.name)}()</b><small>${esc(c.file)}</small>${c.n > 1 ? `<small>×${c.n}</small>` : ''}</span>`;
  if (c.type === 'sql') return `<span class="chip role-sql" title="${esc(c.text)}"><b>${esc(sqlLabel(c.text))}</b><small>SQL</small></span>`;
  return `<span class="chip role-template"><b>${esc(c.name)}</b><small>画面</small></span>`;
}
function requestHTML(r, i, total) {
  const chips = chipsOf(r);
  const route = CTX.R[r.endpoint];
  const ran = r.seq.some((e) => e[0] === 'c' && route && e[2] === route.func);
  const groups = execGroups(r);
  const sqls = r.seq.filter((e) => e[0] === 's');
  let hint = '';
  if (r.error) hint = `<div class="callout ng"><b>エラーが起きました</b>${esc(r.error)}</div>`;
  else if (route && route.login && !ran && r.status >= 300 && r.status < 400)
    hint = `<div class="callout warn"><b>${esc(route.func)}() の中身は、1行も動いていません</b>@login_required が先に「ログインしていない」と判断して、別のURLへ移動させたためです。</div>`;
  else if (!r.endpoint && r.status === 404)
    hint = `<div class="callout warn"><b>このURLに対応する関数がありません</b>routeが見つからないので、404のエラーページ用の関数(errorhandler)が動きます。</div>`;
  const flow = `<span class="chip role-browser"><b>${esc(r.method)} ${esc(r.path)}</b><small>ブラウザ</small></span>` +
    chips.map((c) => `<span class="arrow">→</span>${chipHTML(c)}`).join('') +
    `<span class="arrow">→</span><span class="chip role-browser"><b>${r.status}${r.location ? ' → ' + esc(r.location) : ''}</b><small>応答</small></span>`;
  return `<div class="req">
    <header>${total > 1 ? `<span class="no">${i + 1}</span>` : ''}<b class="mono">${esc(r.method)} ${esc(r.path)}</b><span class="st ${statusClass(r.status)}">${r.status}</span>
      ${r.location ? `<span class="muted small">→ 移動先 ${esc(r.location)}</span>` : ''}<span class="muted small" style="margin-left:auto">${esc(r.time)} / ${r.ms}ms</span></header>
    <div class="body-in">${hint}
      <div class="sec-t">通った道(実際に動いた順)</div><div class="chips">${flow}</div>
      ${groups.length ? `<div class="sec-t">実際に実行された行(💬 でその行の説明)</div>${groups.map(execGroupHTML).join('')}` : ''}
      ${sqls.length ? `<div class="sec-t">DBに実際に送られたSQL</div>${sqls.map((s) => `<div class="sql">${esc(s[1])}<small>${esc(s[2])}</small></div>`).join('')}` : ''}
    </div></div>`;
}
function execGroupHTML(g) {
  const f = CTX.F[g.file];
  const name = g.fn ? g.fn.func + '()' : '(関数の外)';
  return `<div class="fn role-${crole(g.file)}"><h4><b>${esc(name)}</b><small>${esc(g.file)}</small></h4>` +
    g.lines.map((l) => {
      const note = f && f.notes[String(l)];
      return `<div class="xl"><span class="n">${l}</span><span class="c">${esc((f ? f.lines[l - 1] : '').replace(/^\s{0,12}/, '  '))}</span>${note ? `<button class="nb" data-note="1" title="説明を開く">💬</button>` : '<span></span>'}${note ? `<div class="xl-note" hidden>${esc(note)}</div>` : ''}</div>`;
    }).join('') + '</div>';
}
function traceHTML() {
  const gs = groupsOf(S.records);
  if (!gs.length) return `<div class="callout"><b>まだ何も起きていません</b>左のアプリを操作すると、ここに「何が動いたか」が出ます。</div>`;
  const sel = gs.find((g) => g.id === S.selGroup) || gs[gs.length - 1];
  const list = gs.slice(-8).reverse().map((g) => {
    const first = g.reqs[0], last = g.reqs[g.reqs.length - 1];
    return `<button data-g="${g.id}" class="${g.id === sel.id ? 'on' : ''}"><b class="mono">${esc(first.method)} ${esc(first.path)}</b> <span class="st ${statusClass(first.status)}">${first.status}</span>${g.reqs.length > 1 ? ` → … ${last.status}` : ''}</button>`;
  }).join('');
  return `<div class="group-list">${list}</div>
    ${sel.reqs.length > 1 ? `<div class="callout"><b>1回の操作で、リクエストが ${sel.reqs.length} 回処理されました</b>redirect(移動)があると、ブラウザが移動先をもう一度開き直します。</div>` : ''}
    ${sel.reqs.map((r, i) => requestHTML(r, i, sel.reqs.length)).join('')}
    <details><summary>ターミナルに出ている内容を見る</summary><div class="term" id="termLog">${esc(((S.status && S.status.log) || '').trim())}</div></details>`;
}
function refreshTrace() {
  const sel = groupsOf(S.records).find((g) => g.id === S.selGroup);
  S.hit = new Set();
  if (sel && !CTX.step) sel.reqs.forEach((r) => r.seq.forEach((e) => { if (e[0] === 'l') S.hit.add(e[1] + ':' + e[2]); }));
  const m = $('#traceMount');
  if (!m) return;
  m.innerHTML = traceHTML();
  $$('[data-g]', m).forEach((b) => (b.onclick = () => { S.selGroup = Number(b.dataset.g); refreshTrace(); }));
  $$('.chip.x', m).forEach((c) => (c.onclick = () => openFile(c.dataset.file, Number(c.dataset.line))));
  $$('.nb', m).forEach((b) => (b.onclick = () => { const n = b.parentElement.querySelector('.xl-note'); n.hidden = !n.hidden; }));
}

/* ============================================================ 共通: コードの一部を表示する部品 */
function codeBlockHTML(path, from, to, badges = {}) {
  const f = F[path];
  if (!f) return '';
  let h = '';
  for (let n = from; n <= Math.min(to, f.lines.length); n++) {
    if (f.kinds[n - 1] !== 'x') continue;      // コメントと空行は出さない(説明は 💬 で見られる)
    const note = f.notes[String(n)];
    const bd = (badges[n] || []).map((b) => `<button class="mc-bd" data-sel="${esc(b.dst)}" title="${esc(b.label)}:クリックでそのファイルへ">→ ${esc(shortName(b.dst))}</button>`).join('');
    h += `<div class="mc-row"><span class="no">${n}</span><span class="tx">${highlight(f.lines[n - 1], path)}</span><span class="mc-end">${bd}${note ? '<button class="mc-n" title="この行の説明">💬</button>' : ''}</span></div>${note ? `<div class="mc-note" hidden>${esc(note)}</div>` : ''}`;
  }
  return `<div class="mcode">${h}</div>`;
}
function bindCode(root, onSelect) {
  $$('.mc-n', root).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); const n = b.closest('.mc-row').nextElementSibling; if (n) n.hidden = !n.hidden; }));
  $$('.mc-bd', root).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); onSelect && onSelect(b.dataset.sel); }));
}
function badgesOf(path) {
  const m = {};
  A.edges.filter((e) => e.src === path && S.edgeOn[e.kind]).forEach((e) => e.lines.forEach((l) => (m[l] ||= []).push({ dst: e.dst, label: EDGE[e.kind][0] })));
  return m;
}

/* ============================================================ 1 全体像 */
function subtitle(f) {
  const t = f.title || '';
  const m = /^([^(（:：]*)[:：](.+)$/.exec(t);
  const s = m ? m[2] : t;
  return s.length > 17 ? s.slice(0, 16) + '…' : s;
}
function renderMap() {
  const g = L.goal;
  const routes = A.routes.filter((r) => r.kind === 'route');
  $('#content').innerHTML = `
    <div class="card hero">
      <div><h2>${esc(g.title)}</h2><p style="margin:2px 0">${esc(g.text)}</p><ul>${g.bullets.map((b) => `<li>${esc(b)}</li>`).join('')}</ul></div>
      <div><p class="muted small" style="margin-top:0">文章を読むより、先に動かして触ってみるのがおすすめです。</p>
        <button class="btn primary" id="goRun">完成したアプリを動かして見る →</button></div>
    </div>
    <div class="card"><h3 style="margin-bottom:6px">ファイルのつながり(連携図)</h3>
      <p class="muted small" style="margin:0 0 8px">箱=ファイル、線=「どのファイルが、どのファイルを使っているか」。箱をクリックすると、そのファイルの役割とつながりが右に出ます。コードから自動で作っています。</p>
      <div class="map-wrap"><div><div class="legend" id="legend"></div><svg id="mapSvg" class="map-svg"></svg></div><div class="info card" id="mapInfo"></div></div>
    </div>
    <div class="card"><h3 style="margin-bottom:2px">このアプリのURLと、動く関数</h3>
      <p class="muted small" style="margin:0 0 8px">行をクリックすると、その関数のコードがここに開きます。「コードの場所」は、ファイル名と行番号です。</p>
      <table class="routes"><thead><tr><th>URL</th><th>メソッド</th><th>やること</th><th>関数</th><th>コードの場所</th><th>ログイン</th></tr></thead><tbody>
      ${routes.map((r, i) => `<tr class="click" data-i="${i}"><td class="mono">${esc(r.url)}</td>
        <td>${r.methods.map((m) => `<span class="meth">${esc(m)}</span>`).join('')}</td><td>${esc(r.title)}</td>
        <td class="mono small">${esc(r.func)}()</td><td class="mono small"><span class="loc">${esc(r.file)}:${r.start}</span></td><td>${r.login ? '必要' : '-'}</td></tr>`).join('')}
      </tbody></table></div>`;
  $('#goRun').onclick = () => setTab('run');
  $$('.routes tr.click').forEach((tr) => (tr.onclick = () => toggleRouteCode(tr, routes[Number(tr.dataset.i)])));
  drawMap();
}
function toggleRouteCode(tr, r) {
  const next = tr.nextElementSibling;
  if (next && next.classList.contains('code-row')) { next.remove(); tr.classList.remove('open'); return; }
  const fn = A.funcs.find((f) => f.file === r.file && f.func === r.func && f.line === r.line);
  const to = fn ? fn.end : r.start + 30;
  const row = document.createElement('tr');
  row.className = 'code-row';
  row.innerHTML = `<td colspan="6"><div class="small muted" style="margin-bottom:6px">コードの場所: <b class="mono">${esc(r.file)}</b> の ${r.start}〜${to} 行目
      <button class="btn sm" data-open="1" style="margin-left:8px">ファイルで開く →</button></div>${codeBlockHTML(r.file, r.start, to)}</td>`;
  tr.after(row);
  tr.classList.add('open');
  bindCode(row);
  $('[data-open]', row).onclick = () => openFile(r.file, r.start);
}
function drawMap() {
  const W = 210, H = 50, GAP = 12, X = [10, 285, 560, 835], TOP = 32;
  const colOf = (r) => ({ app: 0, config: 0, view: 1, model: 2, form: 2 }[r] ?? 3);
  const cols = [[], [], [], []];
  A.files.forEach((f) => cols[colOf(f.role)].push(f));
  const maxN = Math.max(...cols.map((c) => c.length));
  const totalH = TOP + maxN * (H + GAP) + 10;
  const pos = {};
  cols.forEach((c, ci) => {
    const h = c.length * (H + GAP) - GAP, y0 = TOP + ((maxN * (H + GAP) - GAP) - h) / 2;
    c.forEach((f, i) => (pos[f.path] = { x: X[ci], y: y0 + i * (H + GAP), col: ci }));
  });
  $('#legend').innerHTML = Object.entries(EDGE).map(([k, [label, color, dash]]) =>
    `<label><input type="checkbox" data-k="${k}" ${S.edgeOn[k] ? 'checked' : ''}><span class="sw ${dash ? 'dash' : ''}" style="--ec:${color}"></span>${label}</label>`).join('');
  $$('#legend input').forEach((i) => (i.onchange = () => { S.edgeOn[i.dataset.k] = i.checked; drawMap(); }));
  const sel = S.mapSel;
  const edges = A.edges.filter((e) => S.edgeOn[e.kind] && pos[e.src] && pos[e.dst]);
  const pairCount = {};
  const edgeSvg = edges.map((e) => {
    const key = [e.src, e.dst].sort().join('|');
    const idx = (pairCount[key] = (pairCount[key] || 0) + 1) - 1;
    const a = pos[e.src], b = pos[e.dst], o = (idx - 0.5) * 7 * (idx ? 1 : 0) + (idx ? 0 : -3);
    let d;
    if (a.col < b.col) { const x1 = a.x + W, y1 = a.y + H / 2 + o, x2 = b.x, y2 = b.y + H / 2 + o, c = (x2 - x1) / 2; d = `M${x1} ${y1}C${x1 + c} ${y1} ${x2 - c} ${y2} ${x2} ${y2}`; }
    else if (a.col > b.col) { const x1 = a.x, y1 = a.y + H / 2 + o, x2 = b.x + W, y2 = b.y + H / 2 + o, c = (x1 - x2) / 2; d = `M${x1} ${y1}C${x1 - c} ${y1} ${x2 + c} ${y2} ${x2} ${y2}`; }
    else { const x = a.x + W, y1 = a.y + H / 2 + o, y2 = b.y + H / 2 + o, bl = 46 + Math.abs(y2 - y1) * 0.07; d = `M${x} ${y1}C${x + bl} ${y1} ${x + bl} ${y2} ${x} ${y2}`; }
    const on = sel && (e.src === sel || e.dst === sel);
    const cls = `edge ${EDGE[e.kind][2] ? 'dash' : ''} ${sel ? (on ? 'hl' : 'dim') : ''}`;
    return `<path class="${cls}" d="${d}" style="--ec:${EDGE[e.kind][1]}" marker-end="url(#ar-${e.kind})"><title>${esc(shortName(e.src))} → ${esc(shortName(e.dst))}\n${esc(EDGE[e.kind][0])}: ${esc(e.label)}</title></path>`;
  }).join('');
  const linked = new Set(sel ? [sel, ...edges.filter((e) => e.src === sel || e.dst === sel).flatMap((e) => [e.src, e.dst])] : []);
  const heads = ['入口', '処理(URLごと)', '部品(データ・入力)', '画面・見た目'].map((t, i) => `<text class="col-head" x="${X[i]}" y="16">${t}</text>`).join('');
  const nodes = A.files.map((f) => {
    const p = pos[f.path];
    const cls = `node role-${f.role} ${sel === f.path ? 'sel' : ''} ${sel && !linked.has(f.path) ? 'dim' : ''}`;
    return `<g class="${cls}" data-p="${esc(f.path)}" transform="translate(${p.x},${p.y})"><rect width="${W}" height="${H}"/><rect class="bar" width="6" height="${H}" rx="3"/>
      <text class="t1" x="16" y="21">${esc(shortName(f.path))}</text><text class="t2" x="16" y="39">${esc(subtitle(f))}</text></g>`;
  }).join('');
  const defs = Object.entries(EDGE).map(([k, [, c]]) => `<marker id="ar-${k}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L8 4L0 8z" fill="${c}"/></marker>`).join('');
  const svg = $('#mapSvg');
  svg.setAttribute('viewBox', `0 0 1100 ${totalH}`);
  svg.innerHTML = `<defs>${defs}</defs>${heads}${edgeSvg}${nodes}`;
  $$('.node', svg).forEach((n) => (n.onclick = () => { S.mapSel = S.mapSel === n.dataset.p ? null : n.dataset.p; drawMap(); }));
  drawInfo();
}
function drawInfo() {
  const box = $('#mapInfo'), p = S.mapSel;
  if (!p) { box.innerHTML = `<h3>箱をクリックしてみてください</h3><p class="muted small">そのファイルの<b>コード</b>と、「どの行が、ほかのどのファイルとつながっているか」がここに出ます。</p>`; return; }
  const f = F[p];
  const inc = A.edges.filter((e) => e.dst === p && e.kind !== 'link');
  const incRows = inc.flatMap((e) => e.lines.map((l) => ({ e, l }))).slice(0, 8);
  const routes = A.routes.filter((r) => r.file === p);
  box.innerHTML = `<h3><span class="dotc role-${f.role}"></span>${esc(shortName(p))}</h3>
    <p class="small muted" style="margin:2px 0">${esc(f.roleLabel)} ─ ${esc(f.title)}</p>
    ${routes.length ? `<p class="small" style="margin:4px 0">動く関数: ${routes.map((r) => `<code class="inl">${esc(r.func)}()</code>`).join(' ')}</p>` : ''}
    <div class="sec-t">このファイルのコード <span class="muted">(→ のボタン = ほかのファイルへのつながり。押すと、そのファイルに移ります。💬 = その行の説明)</span></div>
    ${codeBlockHTML(p, 1, f.lines.length, badgesOf(p))}
    ${incRows.length ? `<div class="sec-t">このファイルを使っているコード</div><ul class="inc">${incRows.map(({ e, l }) => `<li><span class="link" data-open="${esc(e.src)}">${esc(shortName(e.src))}:${l}</span> <code>${esc((F[e.src].lines[l - 1] || '').trim().slice(0, 70))}</code></li>`).join('')}</ul>` : ''}
    <button class="btn sm" id="infoOpen" style="margin-top:8px">コードを読むタブで開く →</button>`;
  $('#infoOpen').onclick = () => openFile(p);
  bindCode(box, (dst) => { S.mapSel = dst; drawMap(); });
  $$('.link', box).forEach((l) => (l.onclick = () => { S.mapSel = l.dataset.open; drawMap(); }));
}

/* ============================================================ 2 作る順番(ステップ別の差分) */
const BADGE = { ok: ['✓', 'ok'], warn: ['!', 'warn'], fail: ['×', 'fail'] };
function timelineHTML() {
  // section(章など)が変わるところで、見出しをはさんで折り返す
  let html = '', cur = null;
  S.steps.forEach((s, i) => {
    const sec = L.steps[i].section || '';
    if (sec !== cur) { html += `${cur === null ? '' : '</div>'}${sec ? `<div class="tl-sec">${esc(sec)}</div>` : ''}<div class="tl wrap">`; cur = sec; }
    const p = S.probe && S.probe[i];
    const b = p ? BADGE[p.verdict.state] : ['・', 'none'];
    html += `<button data-i="${i}" class="tl-step ${b[1]} ${i === S.step ? 'on' : ''}"><span class="bd">${b[0]}</span><span class="nm">${esc(stepName(i))}</span><small>${esc(L.steps[i].short || '')}</small></button>`;
  });
  return `${html}</div>
    <div class="small muted" style="margin-top:8px">${S.probe ? '<b class="okc">✓</b> 動く　<b class="warnc">!</b> 起動はできるが、開くとエラー　<b class="failc">×</b> 起動できない' : 'どのステップから動かせるのか、まだ調べていません。'}
      <button class="btn sm" id="probeBtn" ${S.probing ? 'disabled' : ''}>${S.probing ? '調べています…' : S.probe ? 'もう一度調べる' : '全ステップが動くか調べる'}</button></div>`;
}
function checkResultHTML(p, withButton) {
  const v = p.verdict, idx = (id) => S.steps.findIndex((s) => s.id === id);
  const cls = { ok: 'ok', warn: 'warn', fail: 'ng' }[v.state];
  const title = p.script ? v.label : { ok: 'このステップは動く', warn: v.label, fail: 'アプリが起動しない' }[v.state];
  const fixed = p.fixedAt ? `<div style="margin-top:6px">✅ このエラーは <strong>${esc(stepName(idx(p.fixedAt)))}(${esc(L.steps[idx(p.fixedAt)].short || '')})</strong> で直ります。</div>` : (v.state === 'ok' ? '' : '<div style="margin-top:6px">この後のステップでは、まだ直りません。</div>');
  const rows = p.results.map((r) => `<tr class="${r.error ? 'bad' : ''}"><td class="mono">${esc(r.url)}</td><td>${r.hops.map((h) => `<span class="st s${String(h.status)[0]}">${h.status}</span>`).join(' → ')}</td>
    <td class="small">${r.error ? esc(r.error) : (r.status === 404 ? 'このURLの処理は、まだ無い' : '')}</td></tr>`).join('');
  return `<div class="callout ${cls}"><b>${esc(title)}</b>
      ${v.message ? `<code class="inl" style="word-break:break-all">${esc(v.message)}</code>` : ''}
      ${v.hint ? `<div style="margin-top:6px"><b>原因のヒント</b>${esc(v.hint)}</div>` : ''}${fixed}</div>
    ${rows ? `<details ${v.state === 'ok' ? '' : 'open'}><summary>URLごとの結果(実際に開いて調べました)</summary><table class="routes"><thead><tr><th>URL</th><th>結果(移動は → で続く)</th><th>メモ</th></tr></thead><tbody>${rows}</tbody></table></details>` : ''}
    ${v.others && v.others.length ? `<p class="small muted" style="margin:6px 0 0">※ ほかのURLにもエラーがあります(このステップの確認対象ではありません): ${v.others.map((o) => `<code class="inl">${esc(o.url)}</code>`).join(' ')}</p>` : ''}
    ${withButton ? `<button class="btn sm" data-ver="${p.id}" style="margin-top:8px">このステップを動かして確かめる →</button>` : ''}`;
}
async function runProbe() {
  S.probing = true; renderSteps();
  try { S.probe = await api('/api/probe'); } catch (e) { alert(e.message); }
  S.probing = false; renderSteps();
}
const STATUS = { modified: ['変更', 'var(--c-view)'], split: ['分割', 'var(--c-config)'], moved: ['移動', 'var(--c-static)'], added: ['新規', 'var(--ok)'], removed: ['削除', 'var(--ng)'] };
async function renderSteps() {
  if (!S.steps) {
    $('#content').innerHTML = '<p class="loading">差分を作っています…</p>';
    S.steps = await api('/api/steps');
  }
  const st = S.steps[S.step], d = st.diff, pr = S.probe && S.probe[S.step];
  const name = stepName(S.step);
  const prev = S.step > 0 && !L.steps[S.step].fresh ? L.steps[S.step - 1] : null;
  const roleOfPath = (p) => (F[p] ? F[p].role : p.endsWith('.html') ? 'template' : p.endsWith('.css') ? 'static' : 'other');
  const why = st.why.map((w) => { const m = /^【(.+?)】(.*)$/.exec(w); return m ? `<li><span class="wtag">${esc(m[1])}</span>${esc(m[2])}</li>` : `<li>${esc(w)}</li>`; }).join('');
  let status;
  if (!pr) status = `<p class="muted small" style="margin:10px 0 0">このステップが動くかどうかは、上の「全ステップが動くか調べる」を押すと分かります。</p>`;
  else {
    const v = pr.verdict, bd = BADGE[v.state][0], fixIdx = pr.fixedAt ? S.steps.findIndex((x) => x.id === pr.fixedAt) : -1;
    const title = pr.script ? v.label : { ok: '動く', warn: v.label, fail: 'アプリが起動しない' }[v.state];
    status = `<div class="status ${v.state}"><span class="bd">${bd}</span><div><b>${esc(title)}</b>
        ${fixIdx > 0 ? `<div class="small">→ <strong>${esc(stepName(fixIdx))}</strong> で直ります</div>` : v.state !== 'ok' ? '<div class="small">この後のステップでも、まだ直りません</div>' : ''}</div></div>
      <details class="more"><summary>くわしく(原因のヒント・URLごとの結果)</summary>${checkResultHTML(pr, false)}</details>`;
  }
  const statN = d ? `<span class="pill">${d.stats.files}ファイル</span> <span class="pill" style="background:var(--ok-bg);color:var(--ok)">+${d.stats.adds}</span> <span class="pill" style="background:var(--ng-bg);color:var(--ng)">−${d.stats.dels}</span>` : '';
  $('#content').innerHTML = `
    <div class="card"><h3 style="margin-bottom:6px">コードが育つ順番</h3>
      <ol class="howto"><li>下の丸を選ぶ</li><li>「やったこと」を読む</li><li>「動かして確かめる」を押す</li></ol>
      ${timelineHTML()}
    </div>
    <div class="card"><h3>${name}:${esc(st.title)}</h3>
      ${st.summary ? `<p style="margin:4px 0 0">${esc(st.summary)}</p>` : ''}
      ${why ? `<div class="sec-t">やったこと</div><ul class="why">${why}</ul>` : ''}
      ${status}
      ${workCardHTML()}
      <div class="actions">${L.steps[S.step].run ? `<span class="muted small">このファイル(<code class="inl">${esc(L.steps[S.step].run)}</code>)は、Webアプリではなく、ターミナルで <code class="inl">python ${esc(L.steps[S.step].run)}</code> と実行するものです。上の「くわしく」に、実行して表示された内容があります。</span>` : `<button class="btn primary" data-ver="${st.id}">このステップを動かして確かめる →</button>`}
        ${d && prev && prev.scenarios ? `<span class="muted small">前と後を比べる:</span> <button class="btn sm" data-ver="${prev.id}">前を動かす</button> <button class="btn sm" data-ver="">今のコードを動かす</button>` : ''}</div>
    </div>
    ${d ? `<details class="card" id="diffBox" ${S.diffOpen ? 'open' : ''}><summary class="bigsum">コードの変更を見る ${statN}</summary>
        <p class="muted small" style="margin:8px 0">コメントや空行だけの変更は無視して、コードの行だけを比べています。
          <span class="dtag add">+ 追加</span> <span class="dtag del">− 削除</span> <span class="dtag moved">薄い行 = 別のファイルから引っ越した行</span>
          <label style="margin-left:10px"><input type="checkbox" id="hideMoved" ${S.hideMoved ? 'checked' : ''}> 引っ越した行を隠す</label></p>
        ${d.files.map((f) => stepFileHTML(f, d.files.length <= 3)).join('')}
        ${d.unchanged.length ? `<details style="margin-top:8px"><summary class="small muted">変わっていないファイル(${d.unchanged.length})</summary><p class="small muted" style="margin:6px 0 0">${d.unchanged.map((x) => `<code class="inl">${esc(x)}</code>`).join(' ')}</p></details>` : ''}
      </details>`
      : `<details class="card" open><summary class="bigsum">この時点のファイル構成</summary><div class="tree" style="margin-top:8px">${st.tree.map((x) => `<div><span class="dotc role-${roleOfPath(x)}"></span><code>${esc(x)}</code> <span class="muted small">${st.sizes[x]} 行</span></div>`).join('')}</div></details>`}`;
  $$('.tl-step').forEach((b) => (b.onclick = () => { S.step = Number(b.dataset.i); renderSteps(); window.scrollTo(0, 0); }));
  const pb = $('#probeBtn'); if (pb) pb.onclick = runProbe;
  const hm = $('#hideMoved'); if (hm) hm.onchange = () => { S.hideMoved = hm.checked; renderSteps(); };
  const db = $('#diffBox'); if (db) db.addEventListener('toggle', () => { S.diffOpen = db.open; });
  $$('.dfile .nb', $('#content')).forEach((b) => (b.onclick = () => { const n = b.closest('.drow').nextElementSibling; if (n && n.classList.contains('dnote')) n.hidden = !n.hidden; }));
  $$('[data-read]').forEach((b) => (b.onclick = () => openFile(b.dataset.read)));
  $$('[data-ver]').forEach((b) => (b.onclick = async () => { b.disabled = true; await useVersion(b.dataset.ver || null); setTab('run'); }));
  bindWork(st.id);
}

/* ---- 自分で書く(VSCode)。自分のフォルダに書いたコードを、そのステップの正解と比べる */
function workCardHTML() {
  return `<details class="card work" id="workBox" ${S.workOpen ? 'open' : ''} style="margin-top:12px"><summary class="bigsum">自分で書いて進める(VSCode)</summary>
    <ol class="howto v" style="margin:8px 0"><li>「VSCodeで開く」を押す(自分用のフォルダが開く)</li>
      <li><span>「<b>書くサポートを開く</b>」を押して、VSCode の横に並べる。「いま書くもの・役割・書く場所」が出る</span></li>
      <li><span>見ながら打ち込んで、保存(Ctrl+S)する。書けると、サポートが<b>自動で次の行に進む</b></span></li><li>「自分のコードを動かす」で、ブラウザで確かめる</li></ol>
    <div class="actions" style="margin:8px 0"><button class="btn primary" id="wNav">書くサポートを開く(次に書く行と役割)</button></div>
    <div id="wGuide"></div>
    <div class="actions" style="flex-wrap:wrap">
      <button class="btn" id="wOpen">VSCodeで開く</button>
      <button class="btn" id="wPrep" title="このステップの1つ前までのコードを、自分のフォルダに入れる(今のファイルは _backup に移す)">ここまでのコードを用意する</button>
      <button class="btn" id="wCheck">書けたか確認する</button>
      <button class="btn" id="wRun">自分のコードを動かす →</button></div>
    <p class="muted small" id="wPath" style="margin:8px 0 0"></p>
    <div id="wResult"></div></details>`;
}
function bindWork(stepId) {
  const box = $('#workBox'); if (!box) return;
  box.addEventListener('toggle', () => { S.workOpen = box.open; });
  const out = (h) => { $('#wResult').innerHTML = h; };
  api('/api/work/guide?step=' + encodeURIComponent(stepId)).then((g) => {
    const num = ['①', '②', '③', '④', '⑤', '⑥', '⑦', '⑧', '⑨', '⑩', '⑪', '⑫', '⑬', '⑭', '⑮', '⑯', '⑰', '⑱', '⑲', '⑳'];
    const why = (g.why || []).map((w) => `<li>${esc(w)}</li>`).join('');
    const files = g.files.map((f, i) => `<div class="wg-file"><div><b>${num[i] || i + 1 + '.'} <span class="mono">${esc(f.path)}</span></b>
        <span class="muted small">${f.status === 'added' || f.status === 'split' ? '新しく作る' : '今あるファイルに足す'}・${f.adds}行</span></div>
        <div class="small wg-why"><b>なぜ、この順番か</b>:${f.reasons.length ? f.reasons.map(esc).join(' / ') : '(特に決まりはありません)'}</div>
        ${f.note ? `<div class="small wg-why"><b>このファイルで書くこと</b>:${esc(f.note)}</div>` : ''}
        ${f.intro ? `<details class="small" style="margin-top:4px"><summary><b>このファイルの解説</b>(一言でいうと・言葉の説明・なぜ・連携先)</summary><div class="wg-note">${esc(f.intro)}</div></details>` : ''}
        ${f.blocks.length ? `<details class="small" style="margin-top:4px"><summary><b>ファイルの中を、上から1かたまりずつ</b>(${f.blocks.length}かたまり・行ごとの解説つき)</summary><ol class="wg-blocks">${f.blocks.map((b) => `<li><code class="inl">${esc(b.head.length > 70 ? b.head.slice(0, 70) + '…' : b.head)}</code> <span class="muted">${b.n}行</span>
            ${b.items.map((it) => `<div class="wg-item"><code class="wg-code">${esc(it.text)}</code><div class="wg-note">${esc(it.note)}</div></div>`).join('')}</li>`).join('')}</ol></details>` : ''}</div>`).join('');
    $('#wGuide').innerHTML = `<div class="callout" style="margin:6px 0"><b>書く順番の目安(上から)</b>
        ${g.summary ? `<div class="small" style="margin:4px 0">このステップでやること:${esc(g.summary)}</div>` : ''}${why ? `<ul class="why" style="margin:4px 0">${why}</ul>` : ''}
        <div class="small muted">ファイルの順番は「使われるファイルを先に書く」という決まりで並べています(importしたとき、中身がまだ無いと、エラーになるため)。ファイルの中は、上から順に書きます(import を最初に書き、使う名前は、使う前に定義する)。</div></div>${files}`;
  }).catch(() => {});
  api('/api/work/info').then((d) => { $('#wPath').innerHTML = `自分のフォルダ: <code class="inl">${esc(d.path)}</code> ${d.exists ? `(${d.files.length}ファイル)` : '(まだありません)'}`; }).catch(() => {});
  $('#wNav').onclick = () => {
    const url = '/nav?step=' + encodeURIComponent(stepId);
    const w = window.open(url, 'codelabnav', 'width=560,height=920');
    if (w) w.focus(); else location.href = url;            // 小さい窓が開けないときは、この画面で開く
  };
  $('#wOpen').onclick = async () => {
    const d = await api('/api/work/open', { method: 'POST', body: '{}' });
    out(`<div class="callout"><b>${d.opened ? 'VSCode で開きました' : 'フォルダを作りました'}</b>${d.opened ? '' : 'VSCode の「ファイル → フォルダーを開く」で、次の場所を開いてください。'}<br><code class="inl">${esc(d.path)}</code></div>`);
    $('#wPath').innerHTML = `自分のフォルダ: <code class="inl">${esc(d.path)}</code>`;
  };
  $('#wPrep').onclick = async () => {
    if (!confirm('自分のフォルダを、このステップの1つ前までのコードにします。\n今あるファイルは、_backup のフォルダに移します。よいですか?')) return;
    const d = await api('/api/work/prepare', { method: 'POST', body: JSON.stringify({ step: stepId }) });
    out(`<div class="callout"><b>用意しました</b>${d.written.length}ファイルを書きました。${d.backup ? `前のファイルは <code class="inl">${esc(d.backup)}</code> に移しました。` : ''}<br>${d.written.map((x) => `<code class="inl">${esc(x)}</code>`).join(' ') || '(空の状態から始めます)'}</div>`);
    bindWorkInfo();
  };
  $('#wCheck').onclick = async () => {
    const d = await api('/api/work/check?step=' + encodeURIComponent(stepId));
    const rows = d.files.map((f) => {
      if (f.state === 'ok') return `<div class="status ok"><span class="bd">✓</span><div><b class="mono">${esc(f.path)}</b> 一致しました</div></div>`;
      if (f.state === 'missing') return `<div class="status fail"><span class="bd">×</span><div><b class="mono">${esc(f.path)}</b> がまだありません。VSCode でこの名前のファイルを作って、次のコードを書いてください(字下げもそのまま)
        <details class="more" style="margin-top:6px"><summary>書くコードを見る(${f.want.length}行)</summary><pre class="cmp">${esc(f.want.join('\n'))}</pre></details></div></div>`;
      const ds = f.diffs.map((x) => `<div class="small" style="margin:6px 0 0"><b>${esc(x.kind)}</b>(あなたの ${x.line} 行目あたり)
          ${x.mine.length ? `<div class="cmp-l">あなたのコード</div><pre class="cmp">${esc(x.mine.join('\n'))}</pre>` : ''}${x.want.length ? `<div class="cmp-l">${x.mine.length ? '正解' : 'ここに足すコード(字下げもそのまま)'}</div><pre class="cmp">${esc(x.want.join('\n'))}</pre>` : ''}</div>`).join('');
      return `<div class="status warn"><span class="bd">!</span><div><b class="mono">${esc(f.path)}</b> に違いがあります${ds}${f.more ? `<div class="small muted">ほか ${f.more} か所</div>` : ''}</div></div>`;
    }).join('');
    out(`${d.ok ? '<div class="callout"><b>すべて一致しました!</b>次は「自分のコードを動かす」で確かめましょう。</div>' : ''}${rows}
      <p class="muted small">コメント・空行・空白・引用符(\' と ")の違いは、無視しています。字下げの違いは、「書くサポート」で確かめられます。</p>`);
  };
  $('#wRun').onclick = async () => { $('#wRun').disabled = true; try { await useVersion('work'); setTab('run'); } finally { $('#wRun').disabled = false; } };
  function bindWorkInfo() { api('/api/work/info').then((d) => { $('#wPath').innerHTML = `自分のフォルダ: <code class="inl">${esc(d.path)}</code> (${d.files.length}ファイル)`; }); }
}
function stepFileHTML(f, open) {
  const [label, color] = STATUS[f.status];
  const rows = [];
  f.hunks.forEach((h, hi) => {
    if (hi) rows.push('<div class="hsep">⋯</div>');
    h.rows.forEach((r) => {
      if (S.hideMoved && (r.op === 'moved' || r.op === 'moved-del')) return;
      const sign = { add: '+', del: '−', ctx: ' ', moved: '↷', 'moved-del': '↷' }[r.op];
      rows.push(`<div class="drow ${r.op}"><span class="no">${r.old ?? ''}</span><span class="no">${r.new ?? ''}</span><span class="sg">${sign}</span><span class="tx">${highlight(r.text, f.path)}</span>${r.note ? '<button class="nb" title="この行の説明">💬</button>' : '<span></span>'}</div>`);
      if (r.note) rows.push(`<div class="dnote" hidden>${esc(r.note)}</div>`);
    });
  });
  const kept = f.kept ? `<span class="muted small">${f.kept} 行は引っ越し・${f.adds} 行が新しい</span>` : '';
  return `<details class="card dfile" ${open ? 'open' : ''}>
    <summary><span class="sbadge" style="background:${color}">${label}</span><b class="mono">${esc(f.path)}</b>
      ${f.from ? `<span class="muted small">← ${esc(f.from)}${f.status === 'moved' ? ' から移動' : ' から分割'}</span>` : ''}${kept}
      <span class="dstat"><span style="color:var(--ok)">+${f.adds}</span> <span style="color:var(--ng)">−${f.dels}</span></span></summary>
    ${f.note ? `<div class="callout"><b>このファイルでやったこと</b>${esc(f.note)}</div>` : ''}
    <div class="dcode">${rows.join('')}</div>
    ${F[f.path] ? `<button class="btn sm" data-read="${esc(f.path)}" style="margin-top:8px">今のコードを読む →</button>` : ''}
  </details>`;
}

/* ============================================================ 3 動かして見る */
const scenariosNow = () => (CTX.step === 'work' ? L.scenarios : CTX.step ? L.steps.find((x) => x.id === CTX.step).scenarios || [] : L.scenarios);
function versionCardHTML() {
  const vers = [{ id: null, label: '今のコード' }, ...L.steps.map((x, i) => ({ id: x.id, label: `${stepName(i)}:${x.label || x.title}` }))];
  return `<div class="card"><div class="sec-t" style="margin-top:0">どのバージョンのアプリを動かす?(切り替えると、アプリは最初からになります)</div>
      <div class="sc-tabs" style="margin:0">${vers.map((v) => `<button data-v="${v.id || ''}" class="${(v.id || null) === CTX.step ? 'on' : ''}">${esc(v.label)}</button>`).join('')}</div></div>`;
}
function renderRun() {
  const list = scenariosNow();
  if (S.sc >= list.length) S.sc = 0;
  const sc = list[S.sc];
  if (!sc) {   // このバージョンには予測クイズが無い → 自由に操作する
    const stp = L.steps.find((x) => x.id === CTX.step) || { label: '今のコード(最後のサンプルの完成形)', summary: 'この教材には、予測クイズはありません。上の切り替えで、動かしたいステップを選びます(「作る順番」タブの「動かして確かめる」でも選べます)。' };
    const pr = S.probe && S.probe[L.steps.indexOf(stp)];
    $('#content').innerHTML = `${versionCardHTML()}
      <div class="card"><h3>${esc(stp.label || stp.title)}</h3><p style="margin:4px 0">${esc(stp.summary)}</p>
        ${(stp.why || []).length ? `<ul class="why">${stp.why.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>` : ''}
        ${pr ? checkResultHTML(pr, false) : ''}
        <div class="callout"><b>自由に操作してみよう</b>左のアプリで、URLを開いたり、リンクを押したりしてみましょう。エラーが出たら、下の『いま起きたこと』と、左の画面のエラー内容を読んでみます。</div></div>
      <div class="card"><h3>いま起きたこと</h3><div id="traceMount"></div></div>`;
    $$('.sc-tabs button[data-v]').forEach((b) => (b.onclick = async () => { await useVersion(b.dataset.v || null); renderRun(); }));
    refreshTrace();
    return;
  }
  const a = S.ans[sc.id];
  const answered = a !== undefined;
  $('#content').innerHTML = `
    ${versionCardHTML()}
    <div class="card"><h3 style="margin-bottom:4px">やってみよう ― 予測 → 実行 → 確認</h3>
      <p class="muted small" style="margin:0 0 10px">先に「どうなるか」を予測してから、左のアプリを実際に操作します。右下の『いま起きたこと』で、予測と実際を比べましょう。</p>
      <div class="sc-tabs">${list.map((s, i) => `<button data-i="${i}" class="${i === S.sc ? 'on' : ''} ${S.ans[s.id] !== undefined ? 'done' : ''}">${i + 1}. ${esc(s.title)}</button>`).join('')}</div>
      <h4 style="font-size:16px">${S.sc + 1}. ${esc(sc.title)}</h4><p class="muted" style="margin:2px 0 6px">${esc(sc.goal)}</p>
      <div class="sec-t">やること</div>
      <ol class="steps">${sc.steps.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>
      <button class="btn sm" id="scOpen">左の画面で ${esc(sc.open)} を開く</button>
      <div class="sec-t" style="margin-top:16px">予測してみよう</div>
      <div class="q">${esc(sc.question)}</div>
      <div class="choices">${sc.choices.map((c, i) => `<button class="choice ${answered ? (i === sc.answer ? 'right' : i === a ? 'wrong' : '') : ''}" data-c="${i}" ${answered ? 'disabled' : ''}>${esc(c)}</button>`).join('')}</div>
      ${answered ? `<div class="callout ${a === sc.answer ? 'ok' : 'ng'}"><b>${a === sc.answer ? '正解!' : '惜しい!'} 答えは「${esc(sc.choices[sc.answer])}」</b>${esc(sc.explain)}</div>
        <div class="callout"><b>下の『いま起きたこと』で確認するポイント</b>${esc(sc.watch)}</div>` : `<p class="muted small">選ぶと答え合わせが出ます。わからなければ、先に左の画面で操作してみてもOKです。</p>`}
    </div>
    <div class="card"><h3>いま起きたこと</h3><div id="traceMount"></div></div>`;
  $$('.sc-tabs button[data-i]').forEach((b) => (b.onclick = () => { S.sc = Number(b.dataset.i); renderRun(); }));
  $$('.sc-tabs button[data-v]').forEach((b) => (b.onclick = async () => { await useVersion(b.dataset.v || null); renderRun(); }));
  $$('.choice').forEach((b) => (b.onclick = () => { S.ans[sc.id] = Number(b.dataset.c); renderRun(); }));
  $('#scOpen').onclick = () => openPath(sc.open);
  refreshTrace();
}

/* ============================================================ 3 壊してみる */
function renderBreak() {
  const active = S.status && S.status.mutation;
  $('#content').innerHTML = `
    <div class="card"><h3 style="margin-bottom:4px">わざと壊して、「なぜこのコードがあるのか」を知る</h3>
      <p class="muted small" style="margin:0">コードを1か所だけ変えて動かします。変えるのはコピーの方だけなので、元のアプリは壊れません。先に予測してから、実際に動かして確かめましょう。</p></div>
    ${L.mutations.map((m, i) => mutHTML(m, i, active)).join('')}
    <div class="card"><h3>いま起きたこと</h3><div id="traceMount"></div></div>`;
  $$('.mut > header').forEach((h) => (h.onclick = () => { S.mOpen = S.mOpen === h.dataset.id ? null : h.dataset.id; renderBreak(); }));
  $$('.mut .choice').forEach((b) => (b.onclick = () => { S.mAns[b.dataset.m] = Number(b.dataset.c); renderBreak(); }));
  $$('[data-run]').forEach((b) => (b.onclick = () => { S.path = L.start || '/'; restart(b.dataset.run); }));
  $$('[data-undo]').forEach((b) => (b.onclick = () => restart(null)));
  refreshTrace();
}
function mutHTML(m, i, active) {
  const open = S.mOpen === m.id, a = S.mAns[m.id], answered = a !== undefined, on = active === m.id;
  const body = !open ? '' : `<div class="mb">
    <div class="sec-t" style="margin-top:0">変えるコード(${esc(m.file)})</div>
    <div class="diff">${m.find.split('\n').map((l) => `<div class="minus">- ${esc(l)}</div>`).join('')}
      ${m.replace ? m.replace.split('\n').map((l) => `<div class="plus">+ ${esc(l)}</div>`).join('') : `<div class="plus">+ (この部分を削除)</div>`}</div>
    <div class="q">${esc(m.question)}</div>
    <div class="choices">${m.choices.map((c, k) => `<button class="choice ${answered ? (k === m.answer ? 'right' : k === a ? 'wrong' : '') : ''}" data-m="${m.id}" data-c="${k}" ${answered ? 'disabled' : ''}>${esc(c)}</button>`).join('')}</div>
    ${answered ? `<div class="callout ${a === m.answer ? 'ok' : 'ng'}"><b>${a === m.answer ? '正解!' : '惜しい!'}</b>${esc(m.result)}</div>
      <div class="callout"><b>なぜこのコードが必要?</b>${esc(m.why)}</div>` : ''}
    <div class="sec-t">実際に動かして確かめる</div>
    <ol class="steps">${m.how.map((s) => `<li>${esc(s)}</li>`).join('')}</ol>
    ${on ? `<button class="btn" data-undo="1">元に戻す</button> <span class="pill">この変更で動作中</span>` : `<button class="btn primary" data-run="${m.id}">この変更で動かす</button>`}
  </div>`;
  return `<div class="card mut ${open ? 'open' : ''} ${on ? 'active' : ''}"><header data-id="${m.id}"><span class="no">${i + 1}</span><b>${esc(m.title)}</b>${on ? '<span class="pill">変更中</span>' : ''}<span class="muted" style="margin-left:auto">${open ? '▲' : '▼'}</span></header>${body}</div>`;
}

/* ============================================================ 4 コードを読む */
const PY_RE = /("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(#.*$)|\b(from|import|def|class|return|if|elif|else|for|in|not|and|or|is|None|True|False|with|as|try|except|raise|pass|lambda|while|break|continue)\b|(@[\w.]+)|\b(\d+)\b/g;
const HT_RE = /(\{\{.*?\}\}|\{%.*?%\})|(<\/?[a-zA-Z][\w-]*|\/?>)|("[^"]*")/g;
function highlight(text, path) {
  const re = path.endsWith('.py') ? PY_RE : path.endsWith('.html') ? HT_RE : null;
  if (!re) return esc(text);
  let out = '', last = 0;
  text.replace(re, (...a) => {
    const m = a[0], off = a[a.length - 2];
    out += esc(text.slice(last, off));
    let cls;
    if (path.endsWith('.py')) cls = a[1] ? 'tk-s' : a[2] ? 'tk-c' : a[3] ? 'tk-k' : a[4] ? 'tk-d' : 'tk-n';
    else cls = a[1] ? 'tk-j' : a[2] ? 'tk-t' : 'tk-s';
    out += `<span class="${cls}">${esc(m)}</span>`;
    last = off + m.length;
    return m;
  });
  return out + esc(text.slice(last));
}
const KIND_LABEL = { login: '認証', form: 'フォーム', check: 'チェック', get: '受取', set: '書換', 'db-read': 'DB検索', 'db-write': 'DB更新', 'model-new': '新規', flash: 'お知らせ', redirect: '移動', render: '表示', auth: '認証', if: '分岐', else: '分岐' };

function renderRead() {
  $('#content').innerHTML = `<div class="read">
    <div class="card flist" id="flist"></div>
    <div class="card codebox"><div class="cb-head" id="cbHead"></div><div class="code" id="code"></div></div>
    <div class="side card" id="side"></div></div>`;
  drawFileList(); drawCode(); drawSide();
}
function drawFileList() {
  let h = '';
  for (const r of ROLE_ORDER) {
    const fs = A.files.filter((f) => f.role === r);
    if (!fs.length) continue;
    h += `<h4>${esc(A.roles[r])}</h4>` + fs.map((f) => `<button data-p="${esc(f.path)}" class="${f.path === S.file ? 'on' : ''}"><span class="dotc role-${r}"></span>${esc(shortName(f.path))}</button>`).join('');
  }
  $('#flist').innerHTML = h;
  $$('#flist button').forEach((b) => (b.onclick = () => { S.file = b.dataset.p; S.line = null; renderRead(); }));
}
function drawCode() {
  const f = F[S.file];
  $('#cbHead').innerHTML = `<span class="dotc role-${f.role}"></span><b class="mono">${esc(f.path)}</b><span class="muted small">${esc(f.roleLabel)}</span>
    <div class="seg" id="seg">${[['code', 'コードだけ'], ['comment', '元のコメント付き'], ['card', '解説カード付き']].map(([k, t]) => `<button data-m="${k}" class="${S.mode === k ? 'on' : ''}">${t}</button>`).join('')}</div>`;
  $$('#seg button').forEach((b) => (b.onclick = () => { S.mode = b.dataset.m; drawCode(); scrollToLine(); }));
  let h = '', prevBlank = false;
  f.lines.forEach((text, i) => {
    const n = i + 1, k = f.kinds[i], note = f.notes[String(n)];
    if (k === 'c' && S.mode !== 'comment') return;
    if (k === 'b') { if (prevBlank) return; prevBlank = true; } else prevBlank = false;
    const hit = S.hit.has(f.path + ':' + n);
    h += `<div class="row ${k === 'c' ? 'c' : ''} ${k === 'b' ? 'blank' : ''} ${S.line === n ? 'sel' : ''} ${hit ? 'hit' : ''}" data-l="${n}">
      <span class="no">${n}</span><span class="tx">${k === 'c' ? esc(text) : highlight(text, f.path)}</span><span class="mk">${note && S.mode !== 'card' ? '💬' : ''}</span></div>`;
    if (note && S.mode === 'card') h += `<div class="callout-code">${esc(note)}</div>`;
  });
  const hitCount = [...S.hit].filter((x) => x.startsWith(f.path + ':')).length;
  $('#code').innerHTML = h;
  $$('#code .row').forEach((r) => (r.onclick = () => { S.line = Number(r.dataset.l); $$('#code .row.sel').forEach((x) => x.classList.remove('sel')); r.classList.add('sel'); drawSide(); }));
  if (hitCount) $('#cbHead').insertAdjacentHTML('beforeend', `<span class="pill" style="background:var(--ok-bg);color:var(--ok)">緑の線 = 直前の操作で実際に動いた行</span>`);
}
function scrollToLine() {
  if (!S.line) return;
  const el = $(`#code .row[data-l="${S.line}"]`);
  if (el) el.scrollIntoView({ block: 'center' });
}
function drawSide() {
  const f = F[S.file];
  const note = S.line && f.notes[String(S.line)];
  const routes = A.routes.filter((r) => r.file === f.path);
  const out = A.edges.filter((e) => e.src === f.path && e.kind !== 'link'), inc = A.edges.filter((e) => e.dst === f.path && e.kind !== 'link');
  $('#side').innerHTML = `
    ${S.line ? `<h3>${S.line} 行目</h3><div class="callout ${note ? '' : 'warn'}"><b>${note ? '💬 この行の説明' : '説明は書かれていません'}</b><div class="note-box">${esc(note || '行の上にあるコメントが、その行の説明になります。')}</div></div>` : `<div class="callout"><b>行をクリックすると、説明が出ます</b>💬 が付いている行には、コードに書かれたコメントを説明として結びつけています。</div>`}
    <h3 style="margin-top:14px">${esc(f.title)}</h3>
    ${f.summary.length ? `<p class="small muted note-box" style="margin:4px 0 8px">${esc(f.summary.slice(0, 12).join('\n'))}</p>` : ''}
    ${routes.length ? `<div class="sec-t">関数ごとの流れ(クリックで該当行へ)</div><div class="flow">${routes.map((r) => `
      <div class="rt">${esc(r.func)}() <small>${esc(r.url)}</small></div>
      ${r.flow.map((s) => `<button class="step k-${s.kind}" data-l="${s.line}" style="padding-left:${4 + s.depth * 14}px"><span class="tag">${esc(KIND_LABEL[s.kind] || s.kind)}</span><span>${esc(s.label)}</span></button>`).join('')}`).join('')}</div>` : ''}
    ${out.length || inc.length ? `<div class="sec-t">つながっているファイル</div><ul class="small" style="padding-left:18px;margin:4px 0">
      ${out.map((e) => `<li>→ <span class="link" style="color:var(--accent);cursor:pointer" data-open="${esc(e.dst)}">${esc(shortName(e.dst))}</span> <span class="muted">${esc(EDGE[e.kind][0])}</span></li>`).join('')}
      ${inc.map((e) => `<li>← <span class="link" style="color:var(--accent);cursor:pointer" data-open="${esc(e.src)}">${esc(shortName(e.src))}</span> <span class="muted">${esc(EDGE[e.kind][0])}</span></li>`).join('')}</ul>` : ''}`;
  $$('#side .step').forEach((b) => (b.onclick = () => { S.line = Number(b.dataset.l); drawCode(); drawSide(); scrollToLine(); }));
  $$('#side .link').forEach((l) => (l.onclick = () => { S.file = l.dataset.open; S.line = null; renderRead(); }));
}
function openFile(path, line) {
  S.file = path; S.line = line || null;
  if (S.tab !== 'read') setTab('read'); else renderRead();
  scrollToLine();
}

init().catch((e) => { $('#content').innerHTML = `<div class="card"><h3>読み込みに失敗しました</h3><pre>${esc(e.message)}</pre></div>`; });
