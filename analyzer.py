"""analyzer.py
Flask プロジェクトのソースを読んで、教材データ(辞書)を作る。

教材が変わっても作り直せるように、「コードから機械的に取れるもの」だけをここで作る。
  ・ファイルの役割(アプリ本体 / 設定 / モデル / フォーム / ビュー / 画面)
  ・ファイル間のつながり(import / Blueprint登録 / render_template / extends ...)
  ・URL → 関数 の一覧と、関数の中で何をしているかの流れ(flow)
  ・ソースに書かれたコメント(= 教科書・自分で書いた解説)を、直後のコード行に結びつける
AI は使わない。結果はいつも同じになる。
"""
import ast
import io
import re
import tokenize
from pathlib import Path

SEP_CHARS = set("＝=─━-*＊ 　")
SKIP_DIRS = {".git", "__pycache__", "instance", "migrations", ".vscode", ".sandbox", "node_modules", "venv", ".venv"}
ROLE_LABEL = {
    "app": "アプリ本体",
    "config": "設定",
    "model": "モデル(テーブルの設計図)",
    "form": "フォーム(入力欄の設計図)",
    "view": "ビュー(URLごとの処理)",
    "template": "画面(HTML)",
    "static": "見た目(CSS)",
    "other": "その他",
}
ROLE_ORDER = ["app", "config", "view", "model", "form", "template", "static", "other"]


# ---------------------------------------------------------------- コメント抽出
def _clean(lines):
    out = []
    for l in lines:
        l = l.rstrip()
        s = l.strip()
        if not s or set(s) <= SEP_CHARS:
            continue
        out.append(l)
    return "\n".join(out)


def _title_of(text):
    first = text.split("\n")[0] if text else ""
    return first.strip("＝= 　")


def py_notes(src):
    """kinds: 各行の種類('c'=コメント, 'x'=コード, 'b'=空行) / notes: 行番号 → 直前のコメント"""
    lines = src.splitlines()
    kinds, notes, header = [], {}, None
    block, seen_code = [], False
    for i, line in enumerate(lines, 1):
        s = line.strip()
        if not s:
            kinds.append("b")
            if block and not seen_code and header is None:
                header = block
            block = []
            continue
        if s.startswith("#"):
            kinds.append("c")
            t = s[1:]
            block.append(t[1:] if t.startswith(" ") else t)
            continue
        kinds.append("x")
        if not seen_code and header is None and block:
            header = block
        elif block:
            notes[i] = _clean(block)
        seen_code = True
        block = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.COMMENT:
                row, col = tok.start
                if lines[row - 1][:col].strip():
                    t = tok.string[1:].strip()
                    notes[row] = (notes[row] + "\n" + t) if row in notes else t
    except (tokenize.TokenError, IndentationError):
        pass
    return lines, "".join(kinds), notes, _clean(header or [])


COMMENT_RE = re.compile(r"\{#(.*?)#\}|<!--(.*?)-->", re.S)


def tpl_notes(src):
    src = src.replace("\r\n", "\n")
    lines = src.split("\n")
    starts, pos = [], 0
    for l in lines:
        starts.append(pos)
        pos += len(l) + 1
    spans = []
    for m in COMMENT_RE.finditer(src):
        text = m.group(1) if m.group(1) is not None else m.group(2)
        spans.append((m.start(), m.end(), text))
    mask = bytearray(len(src) + 1)
    for s, e, _ in spans:
        for k in range(s, e):
            mask[k] = 1

    def line_of(offset):
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= offset:
                lo = mid
            else:
                hi = mid - 1
        return lo

    span_by_line = {}
    for idx, (s, e, text) in enumerate(spans):
        span_by_line.setdefault(line_of(s), []).append(text)

    kinds, notes, header = [], {}, None
    block, seen_code = [], False
    for i, line in enumerate(lines):
        st = starts[i]
        has_c = any(mask[st + k] for k in range(len(line)))
        has_code = any((not mask[st + k]) and not line[k].isspace() for k in range(len(line)))
        if not line.strip():
            kinds.append("b")
            block = []
            continue
        if has_c and not has_code:
            kinds.append("c")
            for t in span_by_line.get(i, []):
                block.extend(t.strip("\n").split("\n"))
            continue
        kinds.append("x")
        inline = []
        for t in span_by_line.get(i, []):
            inline.extend(t.strip("\n").split("\n"))
        if not seen_code and header is None and block:
            header = block
            block = []
        text = _clean(block + inline)
        if text:
            notes[i + 1] = text
        seen_code = True
        block = []
    if header is None and block and not seen_code:
        header = block
    return lines, "".join(kinds), notes, _clean(header or [])


# ---------------------------------------------------------------- AST ヘルパー
def _const_str(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _short(text, n=90):
    text = re.sub(r"\s+", " ", text)
    return text if len(text) <= n else text[: n - 1] + "…"


def _call_name(call):
    try:
        return ast.unparse(call.func)
    except Exception:
        return ""


def classify(call, model_classes):
    """関数の中の1つの呼び出しを、「教材として意味のある出来事」に分類する"""
    fname = _call_name(call)
    f = call.func
    arg0 = _const_str(call.args[0]) if call.args else None
    if fname == "render_template":
        return "render", f"画面を表示する: {arg0}", {"target": arg0}
    if fname == "redirect":
        target = None
        for n in ast.walk(call):
            if isinstance(n, ast.Call) and _call_name(n) == "url_for" and n.args:
                target = _const_str(n.args[0])
        return "redirect", f"別のURLへ移動させる: {target or ''}", {"target": target}
    if fname == "flash":
        return "flash", f"お知らせを預ける: {arg0 or ''}", {}
    if fname in ("login_user", "logout_user"):
        return "auth", "ログイン状態にする" if fname == "login_user" else "ログアウト状態にする", {}
    if fname.endswith(".check_password"):
        return "auth", "パスワードが合っているか調べる", {}
    if fname.endswith(".set_password"):
        return "auth", "パスワードをハッシュ値にして入れる", {}
    if fname.endswith((".validate_on_submit", ".validate")):
        return "check", "入力チェックをする", {}
    if fname == "db.session.add":
        return "db-write", "DBへ追加する準備をする", {}
    if fname == "db.session.delete":
        return "db-write", "DBから削除する準備をする", {}
    if fname == "db.session.commit":
        return "db-write", "DBに確定して書き込む(commit)", {}
    if "query" in fname.split("(")[0] or ".query" in fname:
        return "db-read", f"DBから探す: {_short(ast.unparse(call), 80)}", {}
    if isinstance(f, ast.Name) and f.id.endswith("Form"):
        return "form", f"フォーム({f.id})を作る", {}
    if isinstance(f, ast.Name) and f.id in model_classes:
        return "model-new", f"新しい {f.id} を作る", {}
    return None


def build_flow(fn, lines, model_classes):
    """関数の中身を、上から順に「出来事のリスト」にする(if の中は depth を1つ深くする)"""
    events = []

    def emit(line, kind, label, depth, **extra):
        code = lines[line - 1].strip() if 0 < line <= len(lines) else ""
        events.append({"line": line, "kind": kind, "label": label, "depth": depth, "code": _short(code, 110), **extra})

    def scan(node, depth):
        if isinstance(node, ast.Call):
            r = classify(node, model_classes)
            if r:
                emit(node.lineno, r[0], r[1], depth, **r[2])
                return
        for child in ast.iter_child_nodes(node):
            scan(child, depth)

    def cond_label(test):
        t = ast.unparse(test)
        if "validate_on_submit" in t:
            return "POSTで送信され、入力チェックを通ったら"
        if "request.method" in t and "POST" in t:
            return "POSTで送信されて" + ("、入力チェックを通ったら" if "validate" in t else "いたら")
        return "もし " + _short(t, 70) + " なら"

    def visit(stmts, depth):
        for st in stmts:
            if isinstance(st, ast.If):
                emit(st.lineno, "if", cond_label(st.test), depth, cond=_short(ast.unparse(st.test), 80))
                visit(st.body, depth + 1)
                if st.orelse:
                    if not (len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If)):
                        emit(st.orelse[0].lineno, "else", "そうでなければ", depth)
                    visit(st.orelse, depth + 1 if not (len(st.orelse) == 1 and isinstance(st.orelse[0], ast.If)) else depth)
            elif isinstance(st, (ast.For, ast.While, ast.With, ast.Try)):
                visit(getattr(st, "body", []), depth + 1)
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            elif isinstance(st, ast.Assign) and isinstance(st.value, ast.Attribute) and ".data" in ast.unparse(st.value) \
                    and not any(isinstance(n, ast.Call) for n in ast.walk(st.value)):
                tgt = ast.unparse(st.targets[0])
                label = f"入力された値を変数に取り出す: {tgt}" if isinstance(st.targets[0], ast.Name) else f"値を書き換える: {tgt}"
                emit(st.lineno, "get" if isinstance(st.targets[0], ast.Name) else "set", label, depth)
            else:
                scan(st, depth)

    visit(fn.body, 0)
    return events


def collect_files(project_dir, exclude=()):
    """教材として読むファイル(.py / .html / .css)を {相対パス: ソース} で返す"""
    root = Path(project_dir)
    out = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts) or rel.as_posix() in set(exclude):
            continue
        if p.suffix in (".py", ".html", ".css"):
            out[rel.as_posix()] = p.read_text(encoding="utf-8")
    return out


# ---------------------------------------------------------------- 本体
def analyze(project_dir, exclude=(), files=None):
    """project_dir のコードを解析する。files({相対パス: ソース})を渡すと、フォルダの代わりにそれを使う"""
    sources = dict(files) if files is not None else collect_files(project_dir, exclude)
    paths = list(sources)

    modules = {r[:-3].replace("/", "."): r for r in paths if r.endswith(".py")}
    trees = {}
    for r in paths:
        if r.endswith(".py"):
            try:
                trees[r] = ast.parse(sources[r])
            except SyntaxError:
                trees[r] = None

    # --- 1周目: ファイルの役割 / モデル・フォームのクラス名
    roles, model_classes = {}, set()
    for r in paths:
        if r.endswith(".html"):
            roles[r] = "template"
        elif r.endswith(".css"):
            roles[r] = "static"
        else:
            tree, role = trees[r], "other"
            if tree:
                for n in ast.walk(tree):
                    if isinstance(n, ast.ClassDef):
                        bases = [ast.unparse(b) for b in n.bases]
                        if any(b.endswith("Model") for b in bases):
                            role = "model"
                            model_classes.add(n.name)
                        elif any(b.endswith("FlaskForm") for b in bases) and role == "other":
                            role = "form"
                        elif n.name == "Config" and role == "other":
                            role = "config"
                for n in tree.body:
                    if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and _call_name(n.value) == "Flask":
                        role = "app"
            roles[r] = role

    edges, routes, funcs = {}, [], []

    def add_edge(src, dst, kind, label, line):
        if src == dst or dst is None:
            return
        e = edges.setdefault((src, dst, kind), {"src": src, "dst": dst, "kind": kind, "labels": [], "lines": []})
        if label and label not in e["labels"]:
            e["labels"].append(label)
        if line and line not in e["lines"]:
            e["lines"].append(line)

    # --- 2周目: Python ファイル
    pending_route_files = []
    for r in paths:
        tree = trees.get(r)
        if not tree:
            continue
        name2mod = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module and n.level == 0 and n.module in modules:
                names = [a.name for a in n.names]
                for a in n.names:
                    name2mod[a.asname or a.name] = n.module
                add_edge(r, modules[n.module], "import", ", ".join(names), n.lineno)
            elif isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in modules:
                        add_edge(r, modules[a.name], "import", a.name, n.lineno)
            elif isinstance(n, ast.Call):
                cn = _call_name(n)
                if cn.endswith("config.from_object") and n.args and _const_str(n.args[0]):
                    mod = _const_str(n.args[0]).rsplit(".", 1)[0]
                    if mod in modules:
                        add_edge(r, modules[mod], "config", "設定を読み込む", n.lineno)
                elif cn.endswith("register_blueprint") and n.args and isinstance(n.args[0], ast.Name):
                    mod = name2mod.get(n.args[0].id)
                    if mod in modules:
                        add_edge(r, modules[mod], "register", f"{n.args[0].id} を登録", n.lineno)
        # Blueprint 変数 → (名前, prefix)
        bps = {}
        for n in tree.body:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and _call_name(n.value) == "Blueprint":
                call = n.value
                bp_name = _const_str(call.args[0]) if call.args else None
                prefix = ""
                for kw in call.keywords:
                    if kw.arg == "url_prefix":
                        prefix = _const_str(kw.value) or ""
                bps[n.targets[0].id] = (bp_name, prefix)
        lines = sources[r].splitlines()
        notes = py_notes(sources[r])[2]
        for n in ast.walk(tree):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            first_dec = min([d.lineno for d in n.decorator_list], default=n.lineno)
            funcs.append({"file": r, "func": n.name, "line": n.lineno, "start": first_dec, "end": getattr(n, "end_lineno", n.lineno)})
            route_info, hook = None, None
            login = any(ast.unparse(d).startswith("login_required") for d in n.decorator_list)
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute):
                    attr, owner = d.func.attr, ast.unparse(d.func.value)
                    if attr == "route":
                        path = _const_str(d.args[0]) if d.args else ""
                        methods = ["GET"]
                        for kw in d.keywords:
                            if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                                methods = [_const_str(e) for e in kw.value.elts]
                        if owner in bps:
                            bp_name, prefix = bps[owner]
                            route_info = (f"{bp_name}.{n.name}", prefix + path, methods)
                        else:
                            route_info = (n.name, path, methods)
                    elif attr == "errorhandler":
                        hook = ("errorhandler", f"エラーが起きたとき: {ast.unparse(d.args[0]) if d.args else ''}")
                elif isinstance(d, ast.Attribute) and d.attr == "user_loader":
                    hook = ("hook", "リクエストのたびに「今ログイン中の人」を作る")
            if not route_info and not hook:
                continue
            flow = build_flow(n, lines, model_classes)
            if login:
                flow.insert(0, {"line": first_dec, "kind": "login", "depth": 0, "label": "ログイン中の人だけが通れる(未ログインならログイン画面へ)",
                                "code": "@login_required"})
            note = notes.get(first_dec, "")
            routes.append({
                "endpoint": route_info[0] if route_info else f"hook:{n.name}",
                "file": r, "func": n.name, "line": n.lineno, "start": first_dec,
                "url": route_info[1] if route_info else hook[1],
                "methods": route_info[2] if route_info else [],
                "login": login,
                "kind": "route" if route_info else hook[0],
                "title": _title_of(note) if note else n.name,
                "flow": flow,
            })
            for ev in flow:
                if ev["kind"] == "render":
                    pending_route_files.append((r, ev["target"], n.name, ev["line"]))
                if ev["kind"] in ("db-read", "db-write", "model-new"):
                    pass

    for rt in routes:
        if roles[rt["file"]] == "other":
            roles[rt["file"]] = "view"

    for src, tpl, fname, line in pending_route_files:
        dst = "templates/" + tpl if tpl else None
        if dst in sources:
            add_edge(src, dst, "render", f"{fname}() が表示", line)

    # --- テンプレートの extends / include / url_for
    endpoint_file = {rt["endpoint"]: rt["file"] for rt in routes}
    for r in paths:
        if roles[r] != "template":
            continue
        tpl_src = sources[r].replace("\r\n", "\n")
        # コメント内の例は拾わない
        no_comment = COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), tpl_src)
        for i, line in enumerate(no_comment.split("\n"), 1):
            for m in re.finditer(r'\{%\s*extends\s+["\']([^"\']+)["\']', line):
                add_edge(r, "templates/" + m.group(1), "extends", "親テンプレート", i)
            for m in re.finditer(r'\{%\s*(?:from|include|import)\s+["\']([^"\']+)["\']', line):
                add_edge(r, "templates/" + m.group(1), "include", "部品を読み込む", i)
            for m in re.finditer(r'url_for\(\s*["\']([\w.]+)["\']', line):
                add_edge(r, endpoint_file.get(m.group(1)), "link", m.group(1), i)

    # --- ファイル情報
    files = []
    for r in paths:
        src = sources[r]
        if r.endswith(".py"):
            lines, kinds, notes, header = py_notes(src)
        elif r.endswith(".html"):
            lines, kinds, notes, header = tpl_notes(src)
        else:
            lines = src.splitlines()
            kinds, notes, header = "".join("x" if l.strip() else "b" for l in lines), {}, ""
        files.append({
            "path": r, "role": roles[r], "roleLabel": ROLE_LABEL[roles[r]],
            "title": _title_of(header) if header else r,
            "summary": header.split("\n")[1:] if header else [],
            "lines": lines, "kinds": kinds, "notes": {str(k): v for k, v in notes.items()},
        })
    files.sort(key=lambda f: (ROLE_ORDER.index(f["role"]), f["path"]))

    return {
        "files": files,
        "edges": [{**e, "label": " / ".join(e["labels"])} for e in edges.values()],
        "routes": routes,
        "funcs": funcs,
        "roles": ROLE_LABEL,
    }


if __name__ == "__main__":
    import json
    import sys
    data = analyze(sys.argv[1], exclude=sys.argv[2:])
    print(json.dumps({k: (v if k != "files" else [f["path"] for f in v]) for k, v in data.items()}, ensure_ascii=False, indent=1)[:6000])
