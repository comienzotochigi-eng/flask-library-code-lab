"""lab.py — Code Lab 本体(教材ビューア)

  python lab.py   →  http://127.0.0.1:5050 を開く

やっていること
  1. 教材アプリのソースを analyzer.py で解析して、画面に渡す
  2. 教材アプリを「コピー(.sandbox)」で起動する(元のファイル・DBは変更しない)
  3. 「壊してみる」では、コピーの方のコードを書き換えて起動し直す
  4. 起動したアプリで起きたこと(trace)を、画面に渡す
  5. 「作る順番」の各ステップを動かして、動くか・どこでエラーになるかを調べる(probe)
"""
import ast
import hashlib
import atexit
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

import probe
from analyzer import _clean as analyzer_clean
from analyzer import analyze, collect_files
from difflib import SequenceMatcher

import html_help
import navi
from steps import build_step, build_steps, materialize

HERE = Path(__file__).resolve().parent
LESSONS = HERE / "lessons"
DEFAULT_LESSON = "library_app"
SANDBOX = HERE / ".sandbox"
TRACE = HERE / ".sandbox_trace.jsonl"
LOG = HERE / ".sandbox.log"
PROBE_DIR = HERE / ".sandbox_probe"
LAB_PORT = 5050
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "instance", "*.pyc", "migrations", ".vscode")

app = Flask(__name__, static_folder=str(HERE / "static"), static_url_path="/static")
app.config["JSON_AS_ASCII"] = False

state = {"proc": None, "mutation": None, "step": None, "started": 0.0, "lesson": DEFAULT_LESSON}
_cache = {}
_probe_lock = threading.Lock()


def lesson_dir():
    return LESSONS / state["lesson"]


def lesson():
    return json.loads((lesson_dir() / "lesson.json").read_text(encoding="utf-8"))


def lesson_names():
    """lessons/ の下で、lesson.json があるフォルダ → [(名前, 題名)]"""
    out = []
    for d in sorted(LESSONS.iterdir()):
        f = d / "lesson.json"
        if f.is_file():
            out.append({"id": d.name, "title": json.loads(f.read_text(encoding="utf-8")).get("title", d.name)})
    return out


def project_dir():
    return (lesson_dir() / lesson()["project"]).resolve()


# ---------------------------------------------------------------- ステップのコード
def step_list():
    """[(ステップの定義, {相対パス: ソース}, 土台のフォルダ)]"""
    if "mat" not in _cache:
        les = lesson()
        _cache["mat"] = [(s, f, r) for s, (f, r) in zip(les["steps"], materialize(lesson_dir(), les))]
    return _cache["mat"]


def step_entry(step_id):
    for s, files, root in step_list():
        if s["id"] == step_id:
            return s, files, root
    raise ValueError("そんなステップはありません")


def get_step_analysis(step_id):
    key = "a:" + step_id
    if key not in _cache:
        _cache[key] = analyze(None, files=step_entry(step_id)[1])
    return _cache[key]


def get_analysis(refresh=False):
    if refresh or "a" not in _cache:
        les = lesson()
        _cache["a"] = analyze(project_dir(), exclude=les.get("exclude", []))
    return _cache["a"]


WORK = HERE / "workspace"          # 自分でコードを書くフォルダ(教材ごとに workspace/<教材名>/)
WORK_EXT = (".py", ".html", ".css", ".js", ".txt", ".json")


def work_dir():
    return WORK / state["lesson"]


def work_files():
    """自分のフォルダの {相対パス: ソース}(ゴミのフォルダは除く)"""
    out, root = {}, work_dir()
    if not root.is_dir():
        return out
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if not p.is_file() or p.suffix not in WORK_EXT or any(x in IGNORE_NAMES for x in rel.parts):
            continue
        out[rel.as_posix()] = p.read_text(encoding="utf-8", errors="replace")
    return out


IGNORE_NAMES = {".git", "__pycache__", "instance", "migrations", ".vscode", ".venv"}


def prepare_dir(dest, step_id=None):
    """dest に、動かすコードをコピーする。step_id があれば、そのステップのコード。無ければ今のコード。
    step_id == "work" なら、自分で書いたフォルダ(workspace)"""
    # Windows では、終了した直後のプロセスがファイルを掴んだままのことがあるので、消せるまで少し待つ
    for _ in range(40):
        if not dest.exists():
            break
        shutil.rmtree(dest, ignore_errors=True)
        if dest.exists():
            time.sleep(0.25)
    if dest.exists():
        raise ValueError("前のアプリがまだ終了していません。数秒待ってから、もう一度操作してください")
    if step_id == "work":
        if not work_dir().is_dir():
            raise ValueError("自分のフォルダがまだありません。「VSCodeで開く」を押して、フォルダを作ってください")
        shutil.copytree(work_dir(), dest, ignore=IGNORE)
        return
    if not step_id:
        shutil.copytree(project_dir(), dest, ignore=IGNORE)
        return
    _, files, root = step_entry(step_id)
    if root is None:                       # 教科書のリストを1つずつ足していく教材には、土台のフォルダが無い
        dest.mkdir(parents=True)
    else:
        shutil.copytree(root, dest, ignore=IGNORE)
    for p in list(dest.rglob("*")):
        if p.is_file() and p.suffix in (".py", ".html", ".css") and p.relative_to(dest).as_posix() not in files:
            p.unlink()
    for rel, src in files.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(src, encoding="utf-8")


# ---------------------------------------------------------------- サンドボックス
def launch(dest, port, trace, log_path):
    les = lesson()
    trace.write_text("", encoding="utf-8")
    log = open(log_path, "w", encoding="utf-8")
    seed = str(lesson_dir() / les["seed"]) if les.get("seed") else ""
    return subprocess.Popen(
        [sys.executable, "-u", str(HERE / "runner.py"), str(dest), str(port), str(trace), seed, les["entry"]],
        stdout=log, stderr=subprocess.STDOUT, cwd=str(HERE), env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


def port_open(port):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_ready(proc, port, timeout=20):
    """起動するか、落ちるまで待つ"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None or port_open(port):
            return
        time.sleep(0.15)


def terminate(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()


def stop_sandbox():
    terminate(state["proc"])
    state["proc"] = None


atexit.register(stop_sandbox)


def start_sandbox(mutation_id=None, step_id=None):
    les = lesson()
    if mutation_id and step_id:
        raise ValueError("ステップのコードには、壊す課題は使えません")
    stop_sandbox()
    prepare_dir(SANDBOX, step_id)
    mutation = None
    if mutation_id:
        mutation = next((m for m in les["mutations"] if m["id"] == mutation_id), None)
        if mutation is None:
            raise ValueError("そんな課題はありません")
        target = SANDBOX / mutation["file"]
        text = target.read_text(encoding="utf-8")
        if mutation["find"] not in text:
            raise ValueError("書き換える対象のコードが見つかりません(教材のコードが変わった可能性があります)")
        target.write_text(text.replace(mutation["find"], mutation["replace"], 1), encoding="utf-8")
    state["mutation"], state["step"] = mutation_id, step_id
    state["proc"] = launch(SANDBOX, les["port"], TRACE, LOG)
    state["started"] = time.time()
    wait_ready(state["proc"], les["port"])


def sandbox_status():
    p = state["proc"]
    les = lesson()
    log = LOG.read_text(encoding="utf-8", errors="replace") if LOG.exists() else ""
    if p is None:
        st = "stopped"
    elif p.poll() is not None:
        st = "failed"
    elif port_open(les["port"]):
        st = "running"
    else:
        st = "starting"
    return {"state": st, "mutation": state["mutation"], "step": state["step"], "port": les["port"], "log": log[-6000:]}


# ---------------------------------------------------------------- 動作チェック(probe)
def probe_script(step, step_id):
    """Webアプリではなく、python で直接実行するファイル(step["run"])を、実行してみる"""
    prepare_dir(PROBE_DIR, step_id)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    out = ""
    if step.get("createTables"):   # 本では先に flask db コマンドでテーブルを作るので、その代わりに create_all する
        code = "import app as m\nwith m.app.app_context():\n    m.db.create_all()"
        subprocess.run([sys.executable, "-c", code], cwd=str(PROBE_DIR), env=env, capture_output=True, timeout=30)
    try:
        r = subprocess.run([sys.executable, step["run"]], cwd=str(PROBE_DIR), env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
        out, ok = (r.stdout + r.stderr).strip(), r.returncode == 0
    except subprocess.TimeoutExpired:
        out, ok = "20秒たっても終わりませんでした(入力待ち、または無限ループの可能性)", False
    return {"id": step_id, "started": ok, "log": out, "results": [], "script": True}


def probe_step(step_id):
    """そのステップのコードを、専用のサンドボックスで起動して、URLを開いてみる"""
    les = lesson()
    step0 = step_entry(step_id)[0]
    if step0.get("run"):
        return probe_script(step0, step_id)
    port = les["port"] + 1
    log_path = HERE / ".sandbox_probe.log"
    prepare_dir(PROBE_DIR, step_id)
    proc = launch(PROBE_DIR, port, HERE / ".sandbox_probe_trace.jsonl", log_path)
    try:
        wait_ready(proc, port)
        started = proc.poll() is None and port_open(port)
        log = log_path.read_text(encoding="utf-8", errors="replace")
        results = []
        if started:
            routes = get_step_analysis(step_id)["routes"]
            step = step_entry(step_id)[0]
            # 確かめたいURL(focus)は、コードにまだ無くても必ず開く(「まだ無い=404」も、学習の大事な情報)
            urls = ["/"] + [u for u in step.get("focus", []) if u != "/"]
            urls += [r["url"] for r in routes if r["kind"] == "route" and "<" not in r["url"] and r["url"] not in urls]
            results = probe.probe_urls(f"http://127.0.0.1:{port}", urls)
    finally:
        terminate(proc)
    return {"id": step_id, "started": started, "log": log, "results": results}


def probe_all(refresh=False):
    """全ステップを調べる。エラーのステップには「どのステップで直るか」(fixedAt)も付ける"""
    with _probe_lock:
        if refresh or "probe" not in _cache:
            steps_def = {s["id"]: s for s, _, _ in step_list()}
            out = [probe_step(s["id"]) for s, _, _ in step_list()]
            for (step, _, _), item in zip(step_list(), out):
                if item.pop("script", False):
                    ok, log = item.pop("started"), item.pop("log")
                    last = [l for l in log.splitlines() if l.strip()]
                    item["verdict"] = ({"state": "ok", "label": "実行できた", "message": log[-600:] or "(表示される内容はありません)", "hint": "", "others": []} if ok else
                                       {"state": "fail", "label": "実行でエラー", "message": last[-1] if last else "(出力なし)", "hint": probe.hint_for(log), "others": []})
                    item["script"] = step["run"]
                    continue
                item["verdict"] = probe.verdict(item.pop("started"), item.pop("log"), item["results"], step.get("focus"))
            for i, item in enumerate(out):
                v = item["verdict"]
                item["fixedAt"] = None
                if v["state"] == "ok":
                    continue
                if "url" not in v and v["state"] == "warn":
                    continue
                for later in out[i + 1:]:
                    if steps_def[later["id"]].get("fresh"):   # 別の出発点から先は、前の流れとは関係ない
                        break
                    if bool(later.get("script")) != bool(item.get("script")):
                        continue                          # Webアプリと、python で実行するファイルは、別の流れ
                    if v["state"] == "fail":
                        fixed = later["verdict"]["state"] != "fail"
                    else:
                        r = next((x for x in later["results"] if x["url"] == v["url"]), None)
                        fixed = later["verdict"]["state"] != "fail" and r is not None and not r["error"]
                    if fixed:
                        item["fixedAt"] = later["id"]
                        break
            _cache["probe"] = out
        return _cache["probe"]


# ---------------------------------------------------------------- API
@app.get("/")
def index():
    return send_from_directory(HERE / "static", "index.html")


@app.get("/api/lesson")
def api_lesson():
    a = get_analysis(refresh=request.args.get("refresh") == "1")
    return jsonify({"analysis": a, "lesson": {**lesson(), "id": state["lesson"]}})


@app.get("/api/lessons")
def api_lessons():
    return jsonify({"current": state["lesson"], "lessons": lesson_names()})


@app.post("/api/lessons/select")
def api_select_lesson():
    """教材を切り替える。サンドボックスを止めて、キャッシュを捨てて、新しい教材のアプリを起動し直す"""
    name = (request.get_json(silent=True) or {}).get("id")
    if name not in [x["id"] for x in lesson_names()]:
        return jsonify({"error": "そんな教材はありません"}), 400
    stop_sandbox()
    state.update(lesson=name, mutation=None, step=None)
    _cache.clear()
    try:
        start_sandbox(None)
    except Exception as e:  # noqa: BLE001  起動できなくても、教材の切り替え自体は成功させる
        print("start failed:", e)
    return jsonify({"current": name})


@app.get("/api/work/info")
def api_work_info():
    return jsonify({"path": str(work_dir()), "exists": work_dir().is_dir(), "files": sorted(work_files())})


@app.post("/api/work/open")
def api_work_open():
    """自分のフォルダを作って、VSCode で開く(code コマンドが無ければ、フォルダの場所だけ返す)。
    {"file": "models.py", "line": 3} を渡すと、そのファイル(無ければ空で作る)の、その行を開く"""
    body = request.get_json(silent=True) or {}
    rel, line = body.get("file"), body.get("line")
    work_dir().mkdir(parents=True, exist_ok=True)
    args, created = [str(work_dir())], False
    if rel:
        if not any(rel in files for _, files, _ in step_list()):       # 教材にあるファイル名だけを受け付ける
            return jsonify({"error": "そのファイルは、この教材にありません"}), 400
        target = work_dir() / rel
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("", encoding="utf-8")
            created = True
        args += ["-g", f"{target}:{int(line or 1)}"]
    code = shutil.which("code")
    opened = False
    if code:
        subprocess.Popen([code, *args], shell=(os.name == "nt"))
        opened = True
    return jsonify({"path": str(work_dir()), "opened": opened, "created": created})


@app.post("/api/work/prepare")
def api_work_prepare():
    """そのステップの「直前までのコード」を、自分のフォルダに用意する(今あるファイルは _backup に移す)"""
    step_id = (request.get_json(silent=True) or {}).get("step")
    try:
        ids = [s["id"] for s, _, _ in step_list()]
        i = ids.index(step_id)
    except ValueError:
        return jsonify({"error": "そんなステップはありません"}), 400
    step, _, _ = step_list()[i]
    before = {} if (i == 0 or step.get("fresh")) else step_list()[i - 1][1]
    root = work_dir()
    root.mkdir(parents=True, exist_ok=True)
    old = [p for p in root.iterdir() if not p.name.startswith("_backup")]
    backup = None
    if old:
        backup = root / ("_backup_" + time.strftime("%Y%m%d-%H%M%S"))
        backup.mkdir()
        for p in old:
            shutil.move(str(p), str(backup / p.name))
    for rel, src in before.items():
        t = root / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_text(src, encoding="utf-8")
    return jsonify({"path": str(root), "written": sorted(before), "backup": backup.name if backup else None})


def _deps(files):
    """{パス: {使っているファイル}}。.py は import、.html は extends/include/import で、他のファイルを使う"""
    out = {p: set() for p in files}
    for p, src in files.items():
        if p.endswith(".py"):
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            for n in ast.walk(tree):
                mods = []
                if isinstance(n, ast.Import):
                    mods = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                    mods = [n.module] + [f"{n.module}.{a.name}" for a in n.names]
                for m in mods:
                    base = m.replace(".", "/")
                    for cand in (base + ".py", base + "/__init__.py"):
                        if cand in files and cand != p:
                            out[p].add(cand)
            for m in re.finditer(r"""from_object\(\s*["']([\w.]+)\.\w+["']""", src):   # app.config.from_object("config.Config")
                cand = m.group(1).replace(".", "/") + ".py"
                if cand in files and cand != p:
                    out[p].add(cand)
        elif p.endswith(".html"):
            for m in re.finditer(r"""\{%\s*(?:extends|include|from|import)\s+["']([^"']+)["']""", src):
                cand = "templates/" + m.group(1)
                if cand in files and cand != p:
                    out[p].add(cand)
    return out


def _blocks(f):
    """差分のファイル f から、足す行のまとまり(class/def など1つ分)を取り出す。
    items: まとまりの中で、解説(コメント)がある行 → 行ごとの解説を、全部出すために持つ"""
    blocks, cur = [], None
    for h in f["hunks"]:
        cur = None
        for r in h["rows"]:
            if r["op"] != "add":
                cur = None
                continue
            top = not r["text"][:1].isspace()
            if cur is None or (top and cur["n"] and not r["text"].lstrip().startswith(("else", "elif", "except", "finally"))):
                cur = {"head": r["text"].strip(), "n": 0, "note": "", "items": []}
                blocks.append(cur)
            cur["n"] += 1
            cur["note"] = cur["note"] or r.get("note", "")
            if r.get("note"):
                cur["items"].append({"text": r["text"].rstrip(), "note": r["note"]})
    return blocks


def _intro(src, path=""):
    """ファイルの先頭にある、コードより前のコメント(ファイル全体の解説・初心者向けガイド)。
    HTML は、先頭の {# … #}(Jinja のコメント)"""
    if path.endswith(".html"):
        m = re.match(r"\s*\{#(.*?)#\}", src, re.S)
        return analyzer_clean(m.group(1).splitlines()) if m else ""
    out = []
    for line in src.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            break
        if s.startswith("#"):
            t = s[1:]
            out.append(t[1:] if t.startswith(" ") else t)
    return analyzer_clean(out)


def _order(cur, todo):
    """書くファイルの順番。使われるファイル(import される側)を先にする。戻り値: (順番, 依存, 互いに使うペア)"""
    deps = _deps(cur)
    cycles = {}                                    # お互いに import し合うペア。入口のファイル(app.py)を先に書く
    entry = lesson()["entry"].split(":")[0].replace(".", "/") + ".py"
    for p, ds in deps.items():
        for q in list(ds):
            if p in deps.get(q, ()):
                cycles.setdefault(p, set()).add(q)
    if entry in cycles:
        order_deps = {p: set(ds) for p, ds in deps.items()}
        order_deps[entry] -= cycles[entry]
    else:
        order_deps = deps
    order, seen = [], set()

    def visit(p):
        if p in seen:
            return
        seen.add(p)
        for q in sorted(order_deps.get(p, ())):
            visit(q)
        if p in todo:
            order.append(p)

    for p in sorted(todo, key=lambda x: (not x.endswith(".py"), x)):
        visit(p)
    order.sort(key=lambda p: not p.endswith(".py"))       # .py を先、.html は後(stable)
    return order, deps, cycles


@app.get("/api/work/guide")
def api_work_guide():
    """このステップで書くファイルの「書く順番」と、その理由。使われるファイル(import される側)を先に書く"""
    step_id = request.args.get("step")
    try:
        ids = [s["id"] for s, _, _ in step_list()]
        i = ids.index(step_id)
    except ValueError:
        return jsonify({"error": "そんなステップはありません"}), 400
    step, cur, _ = step_list()[i]
    before = {} if (i == 0 or step.get("fresh")) else step_list()[i - 1][1]
    # 教科書のコードにはコメントが無いので、解説は、コメント付きの完成形(project)から、同じ行を探して使う
    final = collect_files(project_dir(), lesson().get("exclude", []))
    d = build_step(before, cur, step.get("fileNotes", {}), final, prefer_long=True)
    todo = {f["path"]: f for f in d["files"] if f["status"] != "removed"}
    order, deps, cycles = _order(cur, todo)
    used_by = {p: sorted(q for q, ds in deps.items() if p in ds) for p in cur}
    out = []
    for p in order:
        f = todo[p]
        uses = sorted(deps.get(p, ()))
        reasons = []
        if p.endswith(".html"):
            kids = [q for q in cur if p in deps.get(q, ())]
            if kids:
                reasons.append(f"{', '.join(kids)} が、このページを土台(extends / include / import)にする。土台は、使う側より先に作る")
            views =[q for q in cur if q.endswith(".py") and re.search(r"""render_template\(\s*["']""" + re.escape(p.replace("templates/", "", 1)) + r"""["']""", cur[q])]
            if views:
                reasons.append(f"{', '.join(views)} の render_template が、このページを表示する。表示する側(view)を書いたあとで、ページを作る")
            parents = [u for u in uses]
            if parents:
                reasons.append(f"{', '.join(parents)} を使う(extends / include / import)ので、そちらを先に作っておく")
        else:
            mutual = sorted(cycles.get(p, ()))
            if mutual:
                reasons.append(f"{', '.join(mutual)} とは、お互いに import し合う関係。両方を書き終わるまで、動かない")
            later = [q for q in used_by[p] if q not in mutual]
            if later:
                reasons.append(f"{', '.join(later)} が、このファイルを import する。先に書いておくと、import したときに中身がある")
            before_f = [q for q in uses if q not in mutual]
            if before_f:
                reasons.append(f"このファイルは {', '.join(before_f)} を import する(または名前で読み込む)。そちらを先に書いてある")
            if not reasons:
                reasons.append("このステップで書くファイルは、これ1つだけ。順番は考えなくてよい" if len(order) == 1
                               else "ほかのファイルを使わない独立したファイル。順番は、どこでも構わない")
        mine_i, final_i = _intro(cur[p], p), (_intro(final[p], p) if p in final else "")
        intro = final_i if len(final_i) > len(mine_i) else mine_i      # 長いほう(=くわしいほう)を使う
        out.append({"path": p, "status": f["status"], "note": f.get("note", ""), "reasons": reasons, "intro": intro,
                    "blocks": _blocks(f)[:30], "adds": f["adds"]})
    return jsonify({"files": out, "summary": step.get("summary", ""), "why": step.get("why", [])})


def _nav_plan(i):
    """ステップ i で書くものの正解(かたまりの一覧)。作り直すと重いので、覚えておく"""
    key = f"nav:{i}"
    if key not in _cache:
        steps = step_list()
        step, cur, _ = steps[i]
        before = {} if (i == 0 or step.get("fresh")) else steps[i - 1][1]
        final = collect_files(project_dir(), lesson().get("exclude", []))

        def keys(path, src):
            return [navi.norm(path, t) for _, t in navi.lines_of(path, src)[0]]

        changed = {p for p, src in cur.items() if p not in before or keys(p, src) != keys(p, before[p])}
        order = _order(cur, changed)[0]
        order += sorted(p for p in cur if p not in order)           # このステップで変えないファイルは、後ろ
        files = []
        for p in order:
            exp = navi.build_units(p, cur[p], before.get(p), final.get(p))
            if not exp["units"]:
                continue
            if p.endswith(".html"):                                 # HTML は、初心者向けの解説を付ける
                known = cur if state["lesson"] == "textbook_basic" else {**final, **cur}   # 教科書は、サンプルごとに別のアプリ
                for u in exp["units"]:
                    u["guide"] = html_help.explain(" ".join(x.strip() for x in u["code"]), state["lesson"], p, known)
                    u["generic"] = u["guide"]["summary"]
            mine_i, final_i = _intro(cur[p], p), (_intro(final[p], p) if p in final else "")
            files.append({"path": p, "changed": p in changed, "exp": exp, "before": before.get(p),
                          "intro": final_i if len(final_i) > len(mine_i) else mine_i})
        _cache[key] = files
    return _cache[key]


@app.get("/nav")
def nav_page():
    return send_from_directory(HERE / "static", "nav.html")


@app.get("/api/work/nav")
def api_work_nav():
    """書くサポート: 自分のコードを読んで、かたまりごとの状態と、次に書くものを返す。
    ?rev= が今の内容と同じなら、{"same": true} だけを返す"""
    try:
        ids = [s["id"] for s, _, _ in step_list()]
        step_id = request.args.get("step") or ids[0]
        if step_id not in ids:
            return jsonify({"error": "このステップは、今の教材にありません。Code Lab の画面から、開き直してください"}), 400
        i = ids.index(step_id)
        plan = _nav_plan(i)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    mine = work_files()
    files, prereq = [], []
    for f in plan:
        p, exp = f["path"], f["exp"]
        states, extra, syntax = navi.compare(p, exp, mine.get(p), f["before"])
        units = [{**{k: v for k, v in u.items() if k != "idx"}, **st} for u, st in zip(exp["units"], states)]
        if not f["changed"]:
            lack = sum(u["state"] in ("todo", "partial", "fix") for u in units)
            if lack:
                prereq.append({"path": p, "missing": lack, "exists": p in mine})
            continue
        # 数えるのは、このステップで書く行と、前から足りない行
        for u in units:
            u["count"] = u["isNew"] or u["state"] != "done"
        old_lack = sum(not u["isNew"] and u["state"] in ("todo", "partial") for u in units)
        if f["before"] is not None and old_lack >= 3:
            prereq.append({"path": p, "missing": old_lack, "exists": p in mine})
        total = sum(u["count"] for u in units)
        done = sum(u["count"] and u["state"] in ("done", "moved") for u in units)
        files.append({"path": p, "exists": p in mine, "isNewFile": f["before"] is None, "intro": f["intro"], "units": units,
                      "extra": extra[:12], "extraMore": max(0, len(extra) - 12), "syntax": syntax, "total": total, "done": done,
                      "complete": all(u["state"] in ("done", "moved") for u in units)})
    step = step_list()[i][0]
    data = {"lesson": lesson().get("title", state["lesson"]), "folder": str(work_dir()),
            "step": {"id": step_id, "title": step["title"], "summary": step.get("summary", ""), "why": step.get("why", [])},
            "steps": [{"id": s["id"], "title": s["title"]} for s, _, _ in step_list()],
            "port": lesson()["port"], "files": files, "prereq": prereq,
            "runnable": lesson()["entry"].split(":")[0].replace(".", "/") + ".py" in step_list()[i][1]}      # このステップに、起動の入口があるか
    data["rev"] = hashlib.md5(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    if request.args.get("rev") == data["rev"]:
        return jsonify({"same": True})
    return jsonify(data)


@app.get("/api/work/check")
def api_work_check():
    """自分のコードと、そのステップの正解を比べる(コメント・空行・空白・引用符の違いは無視)"""
    step_id = request.args.get("step")
    try:
        _, expected, _ = step_entry(step_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    mine = work_files()
    files = []
    for rel, src in expected.items():
        want_l = navi.lines_of(rel, src)[0]
        want = [navi.norm(rel, t) for _, t in want_l]
        if rel not in mine:
            files.append({"path": rel, "state": "missing", "diffs": [], "want": [navi.shown(rel, t) for _, t in want_l]})
            continue
        got_l = navi.lines_of(rel, mine[rel])[0]
        got = [navi.norm(rel, t) for _, t in got_l]
        want_raw = [navi.shown(rel, t) for _, t in want_l]   # 表示用は、字下げを残す(Python は字下げが大事)
        diffs = []
        for tag, i1, i2, j1, j2 in SequenceMatcher(None, got, want, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            diffs.append({"line": got_l[i1][0] if i1 < len(got_l) else (got_l[-1][0] + 1 if got_l else 1),
                          "mine": [t.rstrip() for _, t in got_l[i1:i2]], "want": want_raw[j1:j2],
                          "kind": {"replace": "違う", "delete": "余分", "insert": "足りない"}[tag]})
        files.append({"path": rel, "state": "ok" if not diffs else "diff", "diffs": diffs[:6], "more": max(0, len(diffs) - 6)})
    extra = sorted(p for p in mine if p not in expected)
    return jsonify({"ok": all(f["state"] == "ok" for f in files), "files": files, "extra": extra})


@app.get("/api/analysis")
def api_analysis():
    step = request.args.get("step")
    try:
        if step == "work":
            return jsonify(analyze(None, files=work_files()))
        return jsonify(get_step_analysis(step) if step else get_analysis())
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@app.get("/api/steps")
def api_steps():
    try:
        if request.args.get("refresh") == "1" or "steps" not in _cache:
            _cache.pop("mat", None)
            _cache["steps"] = build_steps(lesson_dir(), lesson(), project_dir())
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(_cache["steps"])


@app.get("/api/probe")
def api_probe():
    return jsonify(probe_all(refresh=request.args.get("refresh") == "1"))


@app.post("/api/sandbox/start")
def api_start():
    body = request.get_json(silent=True) or {}
    try:
        start_sandbox(body.get("mutation"), body.get("step"))
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(sandbox_status())


@app.get("/api/sandbox/status")
def api_status():
    return jsonify(sandbox_status())


@app.get("/api/trace")
def api_trace():
    after = int(request.args.get("after", 0))
    lines = TRACE.read_text(encoding="utf-8").splitlines() if TRACE.exists() else []
    recs = []
    for l in lines[after:]:
        try:
            recs.append(json.loads(l))
        except ValueError:
            pass
    return jsonify({"records": recs, "next": len(lines)})


if __name__ == "__main__":
    if len(sys.argv) > 1:              # python lab.py library_app  のように、最初に開く教材を選べる
        if not (LESSONS / sys.argv[1] / "lesson.json").is_file():
            sys.exit(f"教材 {sys.argv[1]} が lessons フォルダにありません")
        state["lesson"] = sys.argv[1]
    start_sandbox(None)
    print(f"\n  Code Lab → http://127.0.0.1:{LAB_PORT}\n")
    app.run(host="127.0.0.1", port=LAB_PORT, debug=False, threaded=True)
