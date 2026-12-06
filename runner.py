"""runner.py
教材のアプリを「隔離したコピー(.sandbox)」の中で起動し、リクエストのたびに
  ・実際に実行された行 / 呼ばれた関数
  ・実際に発行されたSQL
  ・描画されたテンプレート
  ・ステータスコード / 移動先(Location)
を記録(trace.jsonl)する。

元のアプリ(library-app)とそのDBには触らない。使い方:
  python runner.py <sandboxディレクトリ> <port> <trace.jsonl> <seed.py または ''> <module:app>
"""
import importlib
import itertools
import json
import os
import sys
import threading
import time

sandbox, port, trace_path, seed_path, entry = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
sandbox = os.path.realpath(sandbox)
os.chdir(sandbox)
sys.path.insert(0, sandbox)

CAP = 4000            # 1リクエストで記録する出来事の上限
IGNORE = ("/static/", "/favicon.ico", "/__debugger__")
_tl = threading.local()
_ids = itertools.count(1)
_cache = {}


def rel_of(filename):
    r = _cache.get(filename)
    if r is None:
        full = os.path.realpath(filename)
        if full.startswith(sandbox + os.sep) and full.endswith(".py"):
            r = os.path.relpath(full, sandbox).replace("\\", "/")
        else:
            r = ""
        _cache[filename] = r
    return r or None


def make_tracer(events):
    def local(frame, event, arg):
        if event == "line" and len(events) < CAP:
            events.append(["l", rel_of(frame.f_code.co_filename), frame.f_lineno])
        return local

    def global_(frame, event, arg):
        if event == "call":
            rel = rel_of(frame.f_code.co_filename)
            if rel:
                if len(events) < CAP:
                    events.append(["c", rel, frame.f_code.co_name, frame.f_lineno])
                return local
        return None

    return global_


mod_name, var_name = entry.split(":")
try:
    module = importlib.import_module(mod_name)
except BaseException:
    # 起動エラーは、教材のコードの行だけを出す(importlib などの内部の行は、初心者には邪魔)
    import traceback
    etype, err, tb = sys.exc_info()
    frames = [f for f in traceback.extract_tb(tb) if f.filename.startswith(sandbox)]
    for f in frames:
        f.filename = os.path.relpath(f.filename, sandbox).replace("\\", "/")
    print("Traceback (most recent call last):")
    print("".join(traceback.StackSummary.from_list(frames).format()), end="")
    print("".join(traceback.format_exception_only(etype, err)), end="", flush=True)
    sys.exit(1)
app = getattr(module, var_name)

from flask import request, template_rendered  # noqa: E402
from sqlalchemy import event  # noqa: E402

# --- DB を作って、教材用のデータを入れる
if seed_path:
    ns = {}
    exec(compile(open(seed_path, encoding="utf-8").read(), seed_path, "exec"), ns)
    with app.app_context():
        ns["seed"](app)

from sqlalchemy.engine import Engine  # noqa: E402


@event.listens_for(Engine, "before_cursor_execute")
def _on_sql(conn, cursor, statement, parameters, context, executemany):
    ctx = getattr(_tl, "ctx", None)
    if ctx is not None and len(ctx["events"]) < CAP:
        stmt = " ".join(str(statement).split())
        ctx["events"].append(["s", stmt, repr(parameters)[:200]])


@event.listens_for(Engine, "commit")
def _on_commit(conn):
    ctx = getattr(_tl, "ctx", None)
    if ctx is not None and len(ctx["events"]) < CAP:
        ctx["events"].append(["s", "COMMIT", "(確定:ここで初めてDBに書き込まれる)"])


@event.listens_for(Engine, "rollback")
def _on_rollback(conn):
    ctx = getattr(_tl, "ctx", None)
    if ctx is not None and len(ctx["events"]) < CAP:
        ctx["events"].append(["s", "ROLLBACK", "(取り消し:commit されなかった変更は捨てられる)"])


def _on_template(sender, template, context, **extra):
    ctx = getattr(_tl, "ctx", None)
    if ctx is not None and template.name:
        ctx["events"].append(["t", template.name])


template_rendered.connect(_on_template, app)


@app.before_request
def _lab_start():
    if request.path.startswith(IGNORE):
        _tl.ctx = None
        return
    ctx = {"events": [], "t0": time.time(), "done": False}
    _tl.ctx = ctx
    sys.settrace(make_tracer(ctx["events"]))


def _write(rec):
    with open(trace_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


@app.after_request
def _lab_finish(resp):
    ctx = getattr(_tl, "ctx", None)
    if ctx is not None and not ctx["done"]:
        ctx["done"] = True
        _write({
            "id": next(_ids), "time": time.strftime("%H:%M:%S"),
            "method": request.method, "path": request.full_path.rstrip("?"),
            "endpoint": request.endpoint, "status": resp.status_code,
            "location": resp.headers.get("Location"),
            "ms": round((time.time() - ctx["t0"]) * 1000),
            "seq": ctx["events"],
        })
    return resp


@app.teardown_request
def _lab_stop(exc):
    sys.settrace(None)
    ctx = getattr(_tl, "ctx", None)
    if ctx is not None and not ctx["done"]:
        ctx["done"] = True
        _write({
            "id": next(_ids), "time": time.strftime("%H:%M:%S"), "method": request.method,
            "path": request.full_path.rstrip("?"), "endpoint": request.endpoint,
            "status": 500, "location": None, "ms": 0, "seq": ctx["events"], "error": repr(exc),
        })
    _tl.ctx = None


print(f"[lab] ready on http://127.0.0.1:{port}", flush=True)
# デバッグ画面を有効にして、エラーの内容(例外の名前と説明)が分かるようにする
app.run(host="127.0.0.1", port=port, debug=True, use_reloader=False, threaded=True)
