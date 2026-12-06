"""steps.py
「ステップ別の差分」を作る。教科書の章ごと(または途中経過ごと)のコードのフォルダを順に並べて、
隣り合う2つの違いを、コードの行だけで比べる(コメント・空行だけの変更は無視する)。

  ・変更されたファイル: 追加された行 / 削除された行 を表示
  ・フォルダを移動したファイル: 「移動」として、元のファイルとの違いだけを表示
  ・別のファイルから分割されたファイル: 元のファイルから引っ越してきた行は薄く表示し、新しい行だけを目立たせる
"""
from difflib import SequenceMatcher
from pathlib import Path

from analyzer import collect_files, py_notes, tpl_notes

TRIVIAL = 4          # これより短い行(else: や ) など)は、「同じ行」の判定に使わない
STATUS_ORDER = {"modified": 0, "split": 1, "moved": 2, "added": 3, "removed": 4}


def code_lines(rel, src):
    """コードの行だけ [(行番号, 文字列)] と、行ごとのコメント(解説)を返す"""
    if rel.endswith(".py"):
        lines, kinds, notes, _ = py_notes(src)
    elif rel.endswith(".html"):
        lines, kinds, notes, _ = tpl_notes(src)
    else:
        lines = src.splitlines()
        kinds, notes = "".join("x" if l.strip() else "b" for l in lines), {}
    return [(i + 1, lines[i]) for i, k in enumerate(kinds) if k == "x"], notes


def _norm(lines):
    return [t.strip() for _, t in lines]


def _hunks(old, new, new_notes, fallback, moved_out, prefer_long=False):
    """old/new: [(行番号, 文字列)]。変更のあるまとまり(前後2行つき)のリストを返す"""
    a, b = _norm(old), _norm(new)
    sm = SequenceMatcher(None, a, b, autojunk=False)
    hunks, adds, dels = [], 0, 0
    for group in sm.get_grouped_opcodes(2):
        rows = []
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                rows += [{"op": "ctx", "old": old[i][0], "new": new[j][0], "text": new[j][1]} for i, j in zip(range(i1, i2), range(j1, j2))]
                continue
            for i in range(i1, i2):
                gone = a[i] in moved_out and len(a[i]) >= TRIVIAL
                rows.append({"op": "moved-del" if gone else "del", "old": old[i][0], "new": None, "text": old[i][1]})
                dels += 0 if gone else 1
            for j in range(j1, j2):
                rows.append({"op": "add", "old": None, "new": new[j][0], "text": new[j][1], "note": _note(new[j], new_notes, fallback, prefer_long)})
                adds += 1
        hunks.append({"rows": rows})
    return hunks, adds, dels


def _note(item, notes, fallback, prefer_long=False):
    n = notes.get(str(item[0])) or notes.get(item[0])
    other = (fallback or {}).get(item[1].strip(), "")
    if prefer_long and other and len(other) > len(n or ""):    # 完成形のコメントのほうがくわしいときは、そちらを使う
        return other
    return n or other


def build_step(old, new, file_notes, fallback_files, prefer_long=False):
    """old/new: {相対パス: ソース}。戻り値: 1ステップ分の差分"""
    oc = {p: code_lines(p, s) for p, s in old.items()}
    nc = {p: code_lines(p, s) for p, s in new.items()}
    fb = {}
    for p, s in (fallback_files or {}).items():
        lines, notes = code_lines(p, s)
        fb[p] = {t.strip(): (notes.get(n) or notes.get(str(n))) for n, t in lines if notes.get(n) or notes.get(str(n))}

    added = [p for p in new if p not in old]
    removed = [p for p in old if p not in new]
    common = [p for p in new if p in old]

    # 1. フォルダを移動しただけのファイル(中身が似ている)
    renames, used = {}, set()
    for a in added:
        best = None
        for r in removed:
            if r in used or r.rsplit(".", 1)[-1] != a.rsplit(".", 1)[-1]:
                continue
            ratio = SequenceMatcher(None, _norm(oc[r][0]), _norm(nc[a][0]), autojunk=False).ratio()
            if ratio >= 0.6 and (best is None or ratio > best[0]):
                best = (ratio, r)
        if best:
            renames[a] = best[1]
            used.add(best[1])

    # 2. 別のファイルから分割されたファイル(行が、元のどれかのファイルに含まれている)
    split_src = {}
    for a in added:
        if a in renames or len(nc[a][0]) < 5:
            continue
        mine = {t.strip() for _, t in nc[a][0] if len(t.strip()) >= TRIVIAL}
        best = None
        for p, (lines, _) in oc.items():
            theirs = {t.strip() for _, t in lines}
            share = len(mine & theirs) / max(len(mine), 1)
            if share >= 0.5 and (best is None or share > best[0]):
                best = (share, p)
        if best:
            split_src[a] = best[1]

    # 引っ越した行(新しいファイルに存在する行)は、元のファイルでは「削除」ではなく「移動」として薄く扱う
    moved_out = set()
    for a in added:
        moved_out |= {t.strip() for _, t in nc[a][0] if len(t.strip()) >= TRIVIAL}

    files = []
    for p in new:
        if p in common:
            hunks, adds, dels = _hunks(oc[p][0], nc[p][0], nc[p][1], fb.get(p), moved_out, prefer_long)
            if hunks:
                files.append({"path": p, "status": "modified", "from": None, "hunks": hunks, "adds": adds, "dels": dels})
        elif p in renames:
            r = renames[p]
            hunks, adds, dels = _hunks(oc[r][0], nc[p][0], nc[p][1], fb.get(p), set(), prefer_long)
            files.append({"path": p, "status": "moved", "from": r, "hunks": hunks, "adds": adds, "dels": dels})
        else:
            src = split_src.get(p)
            theirs = {t.strip() for _, t in oc[src][0]} if src else set()
            rows, adds, kept = [], 0, 0
            for item in nc[p][0]:
                same = src and item[1].strip() in theirs and len(item[1].strip()) >= TRIVIAL
                rows.append({"op": "moved" if same else "add", "old": None, "new": item[0], "text": item[1],
                             "note": "" if same else _note(item, nc[p][1], fb.get(p), prefer_long)})
                adds += 0 if same else 1
                kept += 1 if same else 0
            files.append({"path": p, "status": "split" if src else "added", "from": src, "hunks": [{"rows": rows}],
                          "adds": adds, "dels": 0, "kept": kept})
    for p in removed:
        if p in used:
            continue
        rows = [{"op": "moved-del" if t.strip() in moved_out and len(t.strip()) >= TRIVIAL else "del", "old": n, "new": None, "text": t}
                for n, t in oc[p][0]]
        files.append({"path": p, "status": "removed", "from": None, "hunks": [{"rows": rows}], "adds": 0,
                      "dels": sum(r["op"] == "del" for r in rows)})
    for f in files:
        f["note"] = file_notes.get(f["path"], "")
    files.sort(key=lambda f: (STATUS_ORDER[f["status"]], not f["path"].endswith(".py"), f["path"]))
    same = [p for p in common if p in new and not any(f["path"] == p for f in files)]
    return {"files": files, "unchanged": same,
            "stats": {"files": len(files), "adds": sum(f["adds"] for f in files), "dels": sum(f["dels"] for f in files)}}


def read_list(lists_dir, name, step_id):
    """教科書のリスト(例: 9-1)の中身を、手元の Sample フォルダから読む。

    "9-1" → <lists_dir>/09章リスト/9-1.txt。リストは出版社の著作物なので、Code Lab には同梱しない。
    """
    if not lists_dir or not Path(lists_dir).is_dir():
        raise ValueError(
            f"{step_id}: 教科書のリスト置き場が見つかりません。lesson.json の listsDir(いまは {lists_dir})に、"
            "『02章から17章までのリスト』フォルダの場所を書いてください")
    chapter = int(name.split("-")[0])
    path = Path(lists_dir) / f"{chapter:02d}章リスト" / f"{name}.txt"
    if not path.is_file():
        raise ValueError(f"{step_id}: リスト {name} のファイルがありません({path})")
    return path.read_text(encoding="utf-8")


def apply_change(files, ch, step_id, lists_dir=None, project_dir=None):
    """1つの変更(change)を、files({相対パス: ソース})に当てはめる。

    {"file": "app.py", "find": "古い文字列", "replace": "新しい文字列"}   … 置き換え(最初の1か所)
    {"file": "app.py", "append": "末尾に足す文字列"}                      … 末尾に追加
    {"file": "admin/views.py", "create": "ファイルの全文"}                … 新しいファイルを作る
    {"file": "app.py", "project": true, "drop": ["books_bp"]}             … 完成したアプリのファイルを使う(drop の文字を含む行だけ除く)
    {"file": "app.py", "list": "2-2", "append": true}                      … 教科書のリスト(断片)を、そのファイルの末尾に足す
    {"file": "models.py", "list": "9-1"}                                   … 教科書のリスト 9-1 の全文を、そのファイルとして保存する
    """
    path = ch["file"]
    if "list" in ch:                       # 教科書のリストを、そのファイルの全文として保存する(新規でも、置き換えでも)
        text = read_list(lists_dir, ch["list"], step_id)
        if ch.get("append"):               # 全文ではなく、1つ前のファイルの末尾に足す断片のリスト
            if path not in files:
                raise ValueError(f"{step_id}: {path} というファイルがありません")
            text = files[path].rstrip("\n") + "\n\n" + text
        files[path] = text
        return
    if ch.get("project"):                  # 完成したアプリのファイルを持ってくる(drop の文字を含む行は除く)
        text = (Path(project_dir) / path).read_text(encoding="utf-8")
        drop = ch.get("drop", [])
        files[path] = "".join(l for l in text.splitlines(keepends=True) if not any(d in l for d in drop))
        return
    if "create" in ch:
        files[path] = ch["create"]
        return
    if path not in files:
        raise ValueError(f"{step_id}: {path} というファイルがありません")
    if "append" in ch:
        files[path] = files[path].rstrip("\n") + "\n" + ch["append"]
        return
    if ch["find"] not in files[path]:
        raise ValueError(f"{step_id}: {path} の中に、置き換える対象のコードが見つかりません: {ch['find'][:40]!r}")
    files[path] = files[path].replace(ch["find"], ch["replace"], 1)


def materialize(base_dir, lesson):
    """各ステップのコードを [({相対パス: ソース}, 土台のフォルダ)] で返す。

    steps の書き方は2通り
      ・{"folder": "..."}   … そのフォルダのコードをそのまま使う(章ごとの完成形など)
                              "fixes": [...] を足すと、そのコピーの上だけで誤りを直せる(元のフォルダは変わらない)
      ・{"changes": [...]}  … 1つ前のステップに、変更を足す(細かい追加を1つずつ並べるとき。
                              最初のステップなら、空の状態に足す。教科書のリストを順に並べるときに使う)
      "fresh": true を付けたステップは、1つ前との差分を取らない(別の出発点)
    """
    exclude = lesson.get("exclude", [])
    lists_dir = (Path(base_dir) / lesson["listsDir"]).resolve() if lesson.get("listsDir") else None
    project = (Path(base_dir) / lesson["project"]).resolve() if lesson.get("project") else None
    out, prev, root = [], {}, None
    for s in lesson["steps"]:
        if "folder" in s:
            root = (Path(base_dir) / s["folder"]).resolve()
            files = collect_files(root, exclude + s.get("exclude", []))
            # fixes: 元のフォルダは変えずに、Code Lab が使うコピーの上だけで直す(教材のコードの誤りの訂正)
            for ch in s.get("fixes", []):
                apply_change(files, ch, s["id"], lists_dir, project)
        else:
            files = {} if s.get("fresh") else dict(prev)   # fresh: 別のサンプルの、最初のステップ
            for ch in s.get("changes", []):
                apply_change(files, ch, s["id"], lists_dir, project)
        out.append((files, root))
        prev = files
    return out


def build_steps(base_dir, lesson, fallback_dir):
    """lesson['steps'] を順に比べる。1番目は出発点(差分なし)"""
    exclude = lesson.get("exclude", [])
    fallback = collect_files(fallback_dir, exclude)
    snaps = [f for f, _ in materialize(base_dir, lesson)]
    out = []
    for i, s in enumerate(lesson["steps"]):
        item = {"id": s["id"], "title": s["title"], "summary": s.get("summary", ""), "why": s.get("why", []),
                "tree": sorted(snaps[i].keys()), "sizes": {p: len(code_lines(p, src)[0]) for p, src in snaps[i].items()}}
        if i > 0 and not s.get("fresh"):
            item["diff"] = build_step(snaps[i - 1], snaps[i], s.get("fileNotes", {}), fallback)
        out.append(item)
    return out
