'use strict';
/* 書くサポート: 自分のフォルダのコードを、1.5秒ごとに調べて、「次に何を書くか・何の役割か」を出す */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
async function api(path, opts = {}) {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...opts });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
const post = (path, body) => api(path, { method: 'POST', body: JSON.stringify(body || {}) });
const store = {
  get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* 覚えられなくても使える */ } },
};

const N = {
  step: new URLSearchParams(location.search).get('step'), data: null, rev: '',
  pick: null,            // 地図で選んだ行 {path, i}。null なら「次に書く行」
  mapFile: null,         // 地図で見ているファイル
  peek: null,            // 「答えを見る」を押した行
  open: {},              // 開いている <details>
  hide: store.get('nvHide') === '1',
};
const isDone = (u) => u.state === 'done' || u.state === 'moved';

/* 次に書くもの: 上から順に、最初の「まだ終わっていない」かたまり(字下げ違いも含む) */
function nextOf(d) {
  for (const f of d.files) {
    const i = f.units.findIndex((u) => !isDone(u));
    if (i >= 0) return { path: f.path, i };
  }
  return null;
}
const fileOf = (path) => N.data.files.find((f) => f.path === path);

function details(key, summary, body, cls = 'small') {
  return `<details class="${cls}" data-key="${esc(key)}" ${N.open[key] ? 'open' : ''}><summary><b>${summary}</b></summary>${body}</details>`;
}

/* 自分の行と正解の行で、違う所に色を付ける(前と後ろの同じ部分を除いた真ん中) */
function markDiff(mine, want) {
  const a = mine.trim(), b = want.trim();
  let p = 0; while (p < a.length && p < b.length && a[p] === b[p]) p++;
  let s = 0; while (s < a.length - p && s < b.length - p && a[a.length - 1 - s] === b[b.length - 1 - s]) s++;
  const m = (t) => `${esc(t.slice(0, p))}${t.length - s > p ? `<mark>${esc(t.slice(p, t.length - s))}</mark>` : ''}${esc(t.slice(t.length - s))}`;
  return [m(a), m(b)];
}
const spaces = (line) => { const m = /^[ \t]*/.exec(line)[0]; return `<span class="ws">${'·'.repeat(m.replace(/\t/g, '    ').length)}</span>${esc(line.slice(m.length))}`; };

function alertHTML(u, hidden) {
  const h = u.hint;
  if (u.state === 'indent') return `<div class="nv-alert"><b>字下げが違います</b>(${h.line} 行目)。行の左のスペースを、<b>${h.need}個</b>にします(今は ${h.have}個)。Python は、字下げで「どこの中か」が決まります。</div>`;
  if (u.state === 'moved') return `<div class="nv-alert"><b>順番が違います</b>(${h.line} 行目にあります)。動きが変わることがあるので、地図の順番と見比べてください。</div>`;
  if (u.state === 'partial') {
    return h.line ? `<div class="nv-alert"><b>書きかけです</b>(${h.line} 行目)。続きを書いて、保存してください。</div>`
      : '<div class="nv-alert"><b>途中まで書けています。</b>残りの行を書いて、保存してください。</div>';
  }
  if (u.state === 'fix') {
    if (hidden) return `<div class="nv-alert"><b>${h.old ? 'この行は、書き換えます' : 'もう少しです。どこかが違います'}</b>(${h.line} 行目)<pre class="nv-code">${esc(h.mine.trim())}</pre></div>`;
    const [a, b] = markDiff(h.mine, h.want);
    return `<div class="nv-alert"><b>${h.old ? '今ある行を、書き換えます' : 'もう少しです。黄色の所が違います'}</b>(${h.line} 行目)
      <div class="small">あなたの行</div><pre class="nv-code">${a}</pre><div class="small">正しい行</div><pre class="nv-code">${b}</pre></div>`;
  }
  return '';
}

function unitCard(path, i, isNext) {
  const f = fileOf(path), u = f.units[i], key = `${path}:${i}`;
  const done = isDone(u), hidden = N.hide && !done && N.peek !== key;
  const head = isNext ? 'いま書くもの' : done ? 'この行は、書けています' : 'この行の説明(地図で選んだ行)';
  const where = u.where.length ? u.where.map((w) => `<code>${esc(w)}</code>`).join(' › ') : '<span class="muted">どのかたまりの中でもない(行のいちばん左から)</span>';
  let place = '';
  if (!done && u.state === 'todo') {
    const under = u.after ? `<code class="inl">${esc(u.after.length > 60 ? u.after.slice(0, 60) + '…' : u.after)}</code> の下の行` : 'ファイルのいちばん上';
    place = `<div class="nv-sec"><b>書く場所</b><p>${under}${u.afterLine ? `(あなたの ${u.afterLine} 行目の下)` : ''}${path.endsWith('.py') ? `。行の左のスペースは <strong>${u.indent}個</strong>` : ''}</p></div>`;
  }
  const code = hidden
    ? `<div class="nv-actions"><button class="btn" data-peek="${esc(key)}">答えを見る</button><span class="muted small">「何を書くか」と「役割」を読んで、先に自分で書いてみてください</span></div>`
    : `<pre class="nv-code">${u.code.map(spaces).join('\n')}</pre>${path.endsWith('.py') && u.indent ? '<div class="muted small">点(·)は、スペースの数です</div>' : ''}`;
  // 解説。【役割】の印があるコメントは分けて出し、印が無いコメントは、前半を出す
  const p = u.parsed, note = u.note || '', shared = u.shared || '';
  const sec = (label, text, key) => (text ? `<div class="nv-sec${key ? ' key' : ''}"><b>${label}</b><p>${esc(text)}</p></div>` : '');
  const g = u.guide;     // HTML の行には、初心者向けの解説が付く
  let body = g ? sec('ひとことで言うと', g.summary, true) : sec('役割', p.role || u.generic, true);
  if (!hidden) {
    if (g) body += g.sections.map(([label, text]) => sec(label, text)).join('') + sec('役割(コードのコメントから)', p.role);
    if (!p.role && (note || shared)) {
      const src = (note || shared).split(/\n\s*■/)[0].split('\n');
      body += sec(note ? 'この行の解説' : 'このかたまりの解説(上の行から続く)', src.slice(0, 10).join('\n') + (src.length > 10 ? '\n…(続きは「くわしい解説」)' : ''), true);
    }
    body += sec('なぜ必要か', p.why) + sec('引数(受け取る値)', p.args) + sec('戻り値(返す値)', p.returns) + sec('無いと、どうなるか', p.without);
  }
  const full = !hidden && (note || shared) ? `<div class="nv-full">${details('full:' + key, 'くわしい解説(全部)', `<div class="wg-note">${esc(note || shared)}</div>`)}</div>` : '';
  return `<div class="card">
    <div class="nv-head">${head}</div>
    <div class="nv-path"><span class="mono"><b>${esc(path)}</b></span> の中の: ${where}</div>
    <span class="nv-kind">${esc(u.kind)}</span><div class="nv-what">${esc(u.what)}</div>
    ${alertHTML(u, hidden)}
    ${code}
    ${place}
    ${body}${full}
    <div class="nv-actions">
      <button class="btn ${isNext ? 'primary' : ''}" data-open="${esc(path)}" data-line="${u.myLine || (u.hint && u.hint.line) || (u.afterLine ? u.afterLine + 1 : 1)}">VSCode でこのファイルを開く</button>
      ${isNext ? '' : '<button class="btn" id="nvBack">次に書く行に戻る</button>'}
    </div>
    ${f.intro ? `<div class="nv-full">${details('intro:' + path, 'このファイル全体の役割(一言でいうと・連携先)', `<div class="wg-note">${esc(f.intro)}</div>`)}</div>` : ''}
  </div>`;
}

function render() {
  const d = N.data;
  $('#nvLesson').textContent = d.lesson;
  const sel = $('#nvStep');
  const idx = d.steps.findIndex((s) => s.id === d.step.id);
  sel.innerHTML = d.steps.map((s, i) => `<option value="${esc(s.id)}" ${i === idx ? 'selected' : ''}>${i + 1}/${d.steps.length} ${esc(s.title)}</option>`).join('');
  $('#nvPrevStep').disabled = idx <= 0; $('#nvNextStep').disabled = idx >= d.steps.length - 1;
  const total = d.files.reduce((a, f) => a + f.total, 0), done = d.files.reduce((a, f) => a + f.done, 0);
  $('#nvBarFill').style.width = (total ? Math.round(done / total * 100) : 100) + '%';
  $('#nvProgress').textContent = `このステップ: ${done} / ${total} 書けた`;
  $('#nvFolder').innerHTML = `自分のフォルダ: <code class="inl">${esc(d.folder)}</code>。VSCode で保存(Ctrl+S)すると、この画面が自動で進みます。`;

  $('#nvPrereq').innerHTML = d.prereq.length ? `<div class="nv-alert"><b>このステップより前のコードが、足りません</b>
      <div class="small">${d.prereq.slice(0, 5).map((p) => `<code class="inl">${esc(p.path)}</code> ${p.exists ? `${p.missing}か所` : '(ファイルが無い)'}`).join('、')}${d.prereq.length > 5 ? ` ほか${d.prereq.length - 5}ファイル` : ''}</div>
      <div class="small">前のステップを自分で書いていないときは、下のボタンで用意できます(今あるファイルは _backup に移します)。</div>
      <div class="nv-actions"><button class="btn" id="nvPrep">ここまでのコードを用意する</button></div></div>` : '';

  const nx = nextOf(d);
  if (N.pick && !(fileOf(N.pick.path) && fileOf(N.pick.path).units[N.pick.i])) N.pick = null;
  const show = N.pick || nx;
  let now = '';
  if (!nx) {
    now = `<div class="card"><div class="nv-what">このステップは、全部書けました!</div>
      <p>${d.runnable ? '「自分のコードを動かす」で、ブラウザで確かめましょう。' : 'このステップには、起動の入口になるファイルがまだ無いので、アプリは動かせません。次のステップへ進みましょう。'}${d.step.summary ? `<br>このステップでやったこと: ${esc(d.step.summary)}` : ''}</p>
      <div class="nv-actions">${d.runnable ? '<button class="btn primary" id="nvRun">自分のコードを動かす</button>' : ''}${idx < d.steps.length - 1 ? `<button class="btn ${d.runnable ? '' : 'primary'}" id="nvGoNext">次のステップへ</button>` : ''}</div>
      <div id="nvRunMsg"></div></div>`;
  }
  if (show) now += unitCard(show.path, show.i, !!nx && !N.pick);
  $('#nvNow').innerHTML = now;

  // 直前に書けた行(何を書いたのかの、ふり返り)
  let prev = '';
  if (nx && !N.pick && nx.i > 0) {
    const u = fileOf(nx.path).units[nx.i - 1];
    if (isDone(u)) {
      prev = `<div class="card"><div class="nv-head">ひとつ上の行(書けた)</div><pre class="nv-code">${u.code.map(spaces).join('\n')}</pre>
        <div class="small" style="margin-top:6px"><b>${esc(u.kind)}</b>: ${esc(u.what)}</div><div class="small">${esc(u.parsed.role || u.generic)}</div>
        <div class="nv-actions"><button class="btn sm" data-pick="${esc(nx.path)}" data-i="${nx.i - 1}">くわしく見る</button></div></div>`;
    }
  }
  $('#nvPrev').innerHTML = prev;

  // 気になる行(正解に無い行・文法エラー)
  const issues = d.files.map((f) => {
    const parts = [];
    if (f.syntax) parts.push(`<div class="small">${f.syntax.line} 行目あたりに、Python の文法エラーがあります(${esc(f.syntax.msg)})。書き途中なら、書き終われば消えます。</div>`);
    if (f.extra.length) parts.push(`<div class="small">正解に無い行(打ち間違いか、消す行):</div><pre class="nv-code">${f.extra.map((x) => `${String(x.line).padStart(3)} 行目  ${esc(x.text.trim())}${x.old ? '   ← 前のステップの行。このステップで消す' : ''}`).join('\n')}${f.extraMore ? `\nほか ${f.extraMore} 行` : ''}</pre>`);
    return parts.length ? `<div style="margin-top:8px"><b class="mono">${esc(f.path)}</b>${parts.join('')}</div>` : '';
  }).join('');
  $('#nvCheck').innerHTML = issues ? `<div class="card"><div class="nv-head">気になる行</div>${issues}</div>` : '';

  // 地図
  if (!N.mapFile || !fileOf(N.mapFile)) N.mapFile = null;
  const mf = fileOf(N.mapFile || (show && show.path) || (d.files[0] || {}).path);
  if (mf) {
    const rows = mf.units.map((u, i) => {
      const isN = nx && nx.path === mf.path && nx.i === i;
      const cls = [isDone(u) ? 'done' : isN ? 'next' : u.state !== 'todo' ? 'warn' : '', show && show.path === mf.path && show.i === i ? 'sel' : '', u.count ? '' : 'old'].join(' ');
      const mark = u.state === 'done' ? '✓' : u.state === 'moved' || u.state === 'indent' || u.state === 'fix' ? '!' : isN ? '▶' : u.state === 'partial' ? '…' : '・';
      const text = N.hide && !isDone(u) && N.peek !== `${mf.path}:${i}` ? ' '.repeat(u.indent) + '(' + u.what + ')' : u.code[0] + (u.code.length > 1 ? ' …' : '');
      return `<li class="${cls}"><button data-pick="${esc(mf.path)}" data-i="${i}"><span class="st">${mark}</span><span class="tx">${esc(text)}</span><span class="kd">${esc(u.kind)}</span></button></li>`;
    }).join('');
    $('#nvMap').innerHTML = `<div class="card"><div class="nv-head">ファイルの地図(行を押すと、その行の役割が上に出ます)</div>
      <div class="nv-tabs">${d.files.map((f, i) => `<button data-file="${esc(f.path)}" class="${f.path === mf.path ? 'on' : ''}">${f.complete ? '✓ ' : `${i + 1}. `}${esc(f.path)} <span class="muted">${f.done}/${f.total}</span></button>`).join('')}</div>
      <ul class="nv-map">${rows}</ul><div class="muted small">上から順に書きます(ファイルも、左から順)。薄い行は、前のステップで書いた行です。</div></div>`;
  } else $('#nvMap').innerHTML = '';
  bind();
}

function bind() {
  $$('details[data-key]').forEach((el) => el.addEventListener('toggle', () => { N.open[el.dataset.key] = el.open; }));
  $$('[data-pick]').forEach((b) => (b.onclick = () => {
    const path = b.dataset.pick, i = Number(b.dataset.i), nx = nextOf(N.data);
    N.pick = nx && nx.path === path && nx.i === i ? null : { path, i };
    N.mapFile = path; render(); $('#nvNow').scrollIntoView({ behavior: 'smooth' });
  }));
  $$('[data-file]').forEach((b) => (b.onclick = () => { N.mapFile = b.dataset.file; render(); }));
  $$('[data-peek]').forEach((b) => (b.onclick = () => { N.peek = b.dataset.peek; render(); }));
  const back = $('#nvBack'); if (back) back.onclick = () => { N.pick = null; N.mapFile = null; render(); };
  $$('[data-open]').forEach((b) => (b.onclick = async () => {
    try {
      const r = await post('/api/work/open', { file: b.dataset.open, line: Number(b.dataset.line) });
      notice(r.opened ? (r.created ? `<code class="inl">${esc(b.dataset.open)}</code> を、空のファイルとして作って、開きました。` : '')
        : `VSCode の「ファイル → フォルダーを開く」で、<code class="inl">${esc(r.path)}</code> を開き、<code class="inl">${esc(b.dataset.open)}</code> を開いてください。`);
      refresh();
    } catch (e) { notice(esc(e.message)); }
  }));
  const prep = $('#nvPrep');
  if (prep) prep.onclick = async () => {
    if (!confirm('自分のフォルダを、このステップの1つ前までのコードにします。\n今あるファイルは、_backup のフォルダに移します。よいですか?')) return;
    const r = await post('/api/work/prepare', { step: N.data.step.id });
    notice(`${r.written.length}ファイルを用意しました。${r.backup ? `前のファイルは <code class="inl">${esc(r.backup)}</code> にあります。` : ''}`);
    refresh();
  };
  const run = $('#nvRun');
  if (run) run.onclick = async () => {
    run.disabled = true; $('#nvRunMsg').innerHTML = '<p class="small muted">起動しています…</p>';
    try {
      const st = await post('/api/sandbox/start', { step: 'work' });
      $('#nvRunMsg').innerHTML = st.state === 'failed'
        ? `<div class="nv-alert"><b>起動できませんでした。</b>いちばん下の行が原因です。<pre class="nv-code">${esc(String(st.log || '').trim().split('\n').slice(-6).join('\n'))}</pre></div>`
        : `<div class="callout ok">起動しました。<a href="http://127.0.0.1:${N.data.port}/" target="_blank">http://127.0.0.1:${N.data.port}/ を開く</a></div>`;
    } catch (e) { $('#nvRunMsg').innerHTML = `<div class="nv-alert">${esc(e.message)}</div>`; }
    run.disabled = false;
  };
  const go = $('#nvGoNext'); if (go) go.onclick = () => moveStep(1);
}

const notice = (html) => { $('#nvNotice').innerHTML = html ? `<div class="callout">${html}</div>` : ''; };
function setStep(id) {
  N.step = id; N.rev = ''; N.pick = null; N.peek = null; N.mapFile = null; N.open = {};
  history.replaceState(null, '', '/nav?step=' + encodeURIComponent(id));
  notice(''); window.scrollTo(0, 0); refresh();
}
function moveStep(k) {
  const s = N.data.steps, i = s.findIndex((x) => x.id === N.data.step.id) + k;
  if (s[i]) setStep(s[i].id);
}

let busy = false, again = false;
async function refresh() {
  if (busy) { again = true; return; }
  busy = true;
  const step = N.step;
  try {
    const q = new URLSearchParams();
    if (step) q.set('step', step);
    if (N.rev) q.set('rev', N.rev);
    const d = await api('/api/work/nav?' + q);
    if (step === N.step && !d.same) {
      const before = N.data && N.data.step.id === d.step.id ? nextOf(N.data) : null;
      N.data = d; N.rev = d.rev; N.step = d.step.id;
      const after = nextOf(d);
      if (before && (!after || before.path !== after.path || before.i !== after.i)) { N.pick = null; N.mapFile = null; N.peek = null; }
      render();
    }
  } catch (e) {
    N.rev = '';
    $('#nvNow').innerHTML = `<div class="nv-alert">${esc(e.message === 'Failed to fetch' ? 'Code Lab が動いていません。start.bat で起動してください。' : e.message)}</div>`;
    ['#nvPrev', '#nvCheck', '#nvMap', '#nvPrereq'].forEach((s) => ($(s).innerHTML = ''));
    if (N.data && !N.data.steps.some((s) => s.id === N.step)) N.step = null;
  }
  busy = false;
  if (again) { again = false; refresh(); }
}

$('#nvHide').checked = N.hide;
$('#nvHide').onchange = (e) => { N.hide = e.target.checked; N.peek = null; store.set('nvHide', N.hide ? '1' : '0'); if (N.data) render(); };
$('#nvStep').onchange = (e) => setStep(e.target.value);
$('#nvPrevStep').onclick = () => moveStep(-1);
$('#nvNextStep').onclick = () => moveStep(1);
refresh();
setInterval(refresh, 1500);
