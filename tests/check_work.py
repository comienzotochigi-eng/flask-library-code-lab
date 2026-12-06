"""自分で書く(ワークスペース)機能の確認。教材 library_app で、用意 → 確認 → 動かす を通す。
実行: python tests/check_work.py
"""
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lab  # noqa: E402

NG = []


def ok(cond, msg):
    print(("OK  " if cond else "NG  ") + msg)
    if not cond:
        NG.append(msg)


tmp = Path(tempfile.mkdtemp())
lab.WORK = tmp
lab.state["lesson"] = "library_app"
c = lab.app.test_client()
ids = [s["id"] for s, _, _ in lab.step_list()]
target = ids[1]
_, expected, _ = lab.step_entry(target)

# 1. 用意する(1つ前までのコード)
r = c.post("/api/work/prepare", json={"step": target}).get_json()
ok(sorted(r["written"]) == sorted(lab.step_list()[0][1]), "用意: 1つ前のステップのファイルが入る")
ok(r["backup"] is None, "用意: 最初は backup なし")

# 2. 確認: まだ足していないので違いが出る
d = c.get("/api/work/check", query_string={"step": target}).get_json()
ok(d["ok"] is False and any(f["state"] in ("diff", "missing") for f in d["files"]), "確認: 書く前は不一致")
ok(any(f["diffs"] for f in d["files"] if f["state"] == "diff") or any(f["state"] == "missing" for f in d["files"]), "確認: 違う行が出る")

# 3. 正解を書く(コメント・インデント違い・空行を混ぜる)→ 一致
for rel, src in expected.items():
    t = tmp / "library_app" / rel
    t.parent.mkdir(parents=True, exist_ok=True)
    if rel.endswith(".py"):
        src = "# 自分のメモ\n\n" + src.replace("\n    ", "\n  ")
    t.write_text(src, encoding="utf-8")
d = c.get("/api/work/check", query_string={"step": target}).get_json()
ok(d["ok"], "確認: コメントや空白が違っても一致  " + str([f for f in d["files"] if f["state"] != "ok"])[:300])

# 4. 1行消すと不一致
first_py = next(p for p in expected if p.endswith(".py"))
t = tmp / "library_app" / first_py
lines = [l for l in t.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
t.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
d = c.get("/api/work/check", query_string={"step": target}).get_json()
bad = [f for f in d["files"] if f["path"] == first_py][0]
ok(not d["ok"] and bad["state"] == "diff" and bad["diffs"][0]["kind"] == "足りない", f"確認: 1行消すと『足りない』になる {bad['diffs'][:1]}")

# 5. 用意し直すと、今のファイルが _backup に移る
r = c.post("/api/work/prepare", json={"step": target}).get_json()
ok(r["backup"] and r["backup"].startswith("_backup_"), "用意: 2回目は _backup に退避")
ok((tmp / "library_app" / r["backup"]).is_dir(), "用意: backup フォルダがある")

# 6. 最後のステップの正解を書いて、動かす
_, expected, _ = lab.step_entry(ids[-1])
first_py = next(p for p in expected if p.endswith(".py"))
for rel, src in expected.items():
    (tmp / "library_app" / rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp / "library_app" / rel).write_text(src, encoding="utf-8")
try:
    s = c.post("/api/sandbox/start", json={"step": "work"}).get_json()
    for _ in range(40):
        s = c.get("/api/sandbox/status").get_json()
        if s["state"] != "starting":
            break
        time.sleep(0.25)
    ok(s["state"] == "running" and s["step"] == "work", f"動かす: 自分のコードで起動 {s['state']}")
    a = c.get("/api/analysis", query_string={"step": "work"}).get_json()
    ok(any(f["path"] == first_py for f in a["files"]), "解析: 自分のフォルダのコードを解析できる")
finally:
    lab.stop_sandbox()

# 7. フォルダが無いときは、分かりやすいエラー
shutil.rmtree(tmp / "library_app")
r = c.post("/api/sandbox/start", json={"step": "work"})
ok(r.status_code == 400 and "自分のフォルダ" in r.get_json()["error"], "動かす: フォルダが無いと400")

# 8. 書くサポート(/api/work/nav): まだ → 打ち間違い → 字下げ違い → 全部書けた
import navi  # noqa: E402


def nav(step):
    return c.get("/api/work/nav", query_string={"step": step}).get_json()


def write(rel, text):
    t = tmp / "library_app" / rel
    t.parent.mkdir(parents=True, exist_ok=True)
    t.write_text(text, encoding="utf-8")


_, expected, _ = lab.step_entry(ids[0])
d = nav(ids[0])
units = [u for f in d["files"] for u in f["units"]]
ok(units and all(u["state"] == "todo" and u["kind"] and u["what"] for u in units), "サポート: 書く前は、全部「まだ」で、種類と説明が付く")
ok(d["runnable"] is False, "サポート: app.py が無いステップは、動かせないと分かる")
head = [u["code"][0] for u in d["files"][0]["units"][:3]]
rel = d["files"][0]["path"]
write(rel, head[0] + "\n" + head[1] + "\n" + head[2].replace("=", "= =", 1) + "\n")
u = nav(ids[0])["files"][0]["units"]
ok([x["state"] for x in u[:3]] == ["done", "done", "fix"] and u[2]["hint"]["line"] == 3, f"サポート: 打ち間違いの行番号が出る {[x['state'] for x in u[:3]]}")
write(rel, head[0] + "\n" + head[1].strip() + "\n")
u = nav(ids[0])["files"][0]["units"]
ok(u[1]["state"] == "indent" and u[1]["hint"]["need"] == 4, f"サポート: 字下げ違いが分かる {u[1]['state']}")
for p, src in expected.items():
    write(p, src)
d = nav(ids[0])
ok(all(f["complete"] and f["done"] == f["total"] and not f["extra"] for f in d["files"]) and not d["prereq"], "サポート: 正解を書くと、全部「書けた」")
ok(c.get("/api/work/nav", query_string={"step": ids[0], "rev": d["rev"]}).get_json() == {"same": True}, "サポート: 変化が無ければ same")
ok(navi.norm("a.py", 'x = f( "a" )  # メモ') == navi.norm("a.py", "x=f('a')"), "サポート: 空白・引用符・コメントの違いは無視")
ok(c.post("/api/work/open", json={"file": "../x.py"}).status_code == 400, "サポート: 教材に無いファイル名は開かない")
ok(c.get("/nav").status_code == 200, "サポート: 画面が開く")

# 9. どの教材の、どのステップでも: 何も書かないと「まだ」、正解を書くと全部「書けた」
for name in [x["id"] for x in lab.lesson_names()]:
    lab.state["lesson"] = name
    lab._cache.clear()
    try:
        steps = lab.step_list()
    except ValueError as e:
        print("--  ", name, "は飛ばします:", e)
        continue
    wrong = []
    for s, files, _ in steps:
        shutil.rmtree(tmp / name, ignore_errors=True)
        if any(u["state"] != "todo" for f in nav(s["id"])["files"] for u in f["units"]):
            wrong.append((s["id"], "empty"))
        for p, src in files.items():
            (tmp / name / p).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name / p).write_text(src, encoding="utf-8")
        d = nav(s["id"])
        if d["prereq"] or not all(f["complete"] and not f["extra"] for f in d["files"]):
            wrong.append((s["id"], "full"))
        if not c.get("/api/work/check", query_string={"step": s["id"]}).get_json()["ok"]:
            wrong.append((s["id"], "check"))
    ok(not wrong, f"サポート: {name} の全{len(steps)}ステップ  {wrong[:5]}")

shutil.rmtree(tmp, ignore_errors=True)
print("\n結果:", "すべて成功" if not NG else f"{len(NG)}件失敗")
sys.exit(1 if NG else 0)
