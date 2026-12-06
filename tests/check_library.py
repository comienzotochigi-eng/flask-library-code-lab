"""教材データ(lesson.json)の「答え」が、実際の動きと合っているかを自動で確かめる。

  python tests/check_library.py      (lab.py を起動した状態で実行する)

教材のコードが変わったときに、「壊してみる」の答えや説明がズレていないかを見つけるためのもの。
"""
import http.cookiejar
import json
import re
import sys
import urllib.parse
import urllib.request

LAB = "http://127.0.0.1:5050"
APP = "http://127.0.0.1:5061"


def lab(path, body=None):
    req = urllib.request.Request(LAB + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req).read())


class Client:
    """リダイレクトを自動で追わないブラウザ役"""

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), self.NoRedirect)

    def req(self, path, data=None):
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        try:
            r = self.op.open(APP + path, body)
            return r.status, r.read().decode("utf-8", "replace"), None
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace"), e.headers.get("Location")

    def token(self, path):
        _, html, _ = self.req(path)
        m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html)
        return m.group(1) if m else ""

    def post(self, path, **fields):
        fields["csrf_token"] = self.token(path)
        fields.setdefault("submit", "x")
        return self.req(path, fields)

    def login(self, user="demo", pw="demo1!"):
        return self.post("/auth/", username=user, password=pw)


fails = []


def check(name, cond, detail=""):
    print(("  OK  " if cond else "  NG  ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def records():
    return lab("/api/trace?after=0")["records"]


def sqls(recs):
    return [e[1] for r in recs for e in r["seq"] if e[0] == "s"]


class C2(Client):
    def login(self, user="demo", pw="demo1!"):
        return self.post("/admin/", username=user, password=pw)


Client = C2
lab("/api/lessons/select", {"id": "library_app"})
print("[通常の動き]")
lab("/api/sandbox/start", {})
c = Client()
st, _, loc = c.req("/borrow/")
check("s1 未ログインで /borrow/ → 302 で /admin/ へ", st == 302 and "/admin/" in (loc or ""), f"{st} {loc}")
st, _, loc = c.login()
check("s2 ログイン → /admin/top へ移動", st == 302 and "/admin/top" in (loc or ""), f"{st} {loc}")
n0 = len(records())
st, _, loc = c.post("/borrow/new", user_id="1", book_id="1")
q = sqls(records()[n0:])
check("s3 貸出 → 302 で貸出中一覧へ", st == 302 and "/borrow/" in (loc or ""), f"{st} {loc}")
check("s3 INSERT INTO borrows と UPDATE books と COMMIT", any(x.startswith("INSERT INTO borrows") for x in q) and any(x.startswith("UPDATE books") for x in q) and "COMMIT" in q, q)
_, html, _ = c.req("/books/")
check("s3 在庫が 2 → 1 に減る", "<td>1</td>" in html.split("吾輩は猫である")[1].split("</tr>")[0].replace("<td>夏目漱石</td>", "").replace("<td>小説</td>", ""), "")
n0 = len(records())
st, html, _ = c.post("/borrow/new", user_id="1", book_id="3")
q = sqls(records()[n0:])
check("s4 在庫0 → 200 でエラー表示", st == 200 and "在庫がない" in html, st)
check("s4 INSERT INTO borrows が出ない", not any(x.startswith("INSERT INTO borrows") for x in q))
check("s4 validate_book_id が呼ばれる", any(e[0] == "c" and e[2] == "validate_book_id" for r in records()[n0:] for e in r["seq"]))
n0 = len(records())
st, _, loc = c.req("/borrow/1/return")
q = sqls(records()[n0:])
check("s5 返却 → 302", st == 302, st)
check("s5 UPDATE borrows / UPDATE books があり、DELETE は無い", any(x.startswith("UPDATE borrows") for x in q) and any(x.startswith("UPDATE books") for x in q) and not any("DELETE" in x for x in q), q)
c.req("/borrow/1/return")
_, html, _ = c.req("/books/")
row = html.split("吾輩は猫である")[1].split("</tr>")[0]
check("s5 返却を2回開いても、在庫は 2 のまま", "<td>2</td>" in row, row)
st, html, _ = c.post("/users/new", name="x", email="yamada@example.com")
check("s6 同じメール → 200 でエラー", st == 200 and "すでに登録" in html, st)

print("[壊してみる]")
les = lab("/api/lesson")["lesson"]
for m in les["mutations"]:
    r = lab("/api/sandbox/start", {"mutation": m["id"]})
    c = Client()
    if m["id"] == "m1":
        check("m1 アプリが起動しない", r["state"] == "failed" and "string" in r["log"], r["state"])
        continue
    check(f"{m['id']} 起動する", r["state"] == "running", r["state"])
    if m["id"] == "m7":
        st, _, _ = c.login()
        st2, _, _ = c.req("/admin/top")
        check("m7 ログイン後のトップが 500(BuildError)", st2 == 500, st2)
        continue
    c.login()
    if m["id"] == "m2":
        c.post("/borrow/new", user_id="1", book_id="1")
        _, html, _ = c.req("/books/")
        check("m2 貸出しても在庫が減らない(2のまま)", "<td>2</td>" in html.split("吾輩は猫である")[1].split("</tr>")[0])
    elif m["id"] == "m3":
        n0 = len(records())
        c.post("/borrow/new", user_id="1", book_id="1")
        _, html, _ = c.req("/borrow/")
        check("m3 貸出中一覧が空(記録されない)", "山田太郎" not in html)
    elif m["id"] == "m4":
        st, _, _ = c.post("/borrow/new", user_id="1", book_id="3")
        _, html, _ = c.req("/books/")
        check("m4 在庫0の本が貸せて、在庫が -1", st == 302 and "<td>-1</td>" in html, st)
    elif m["id"] == "m5":
        c.post("/borrow/new", user_id="1", book_id="2")
        c.req("/borrow/1/return"); c.req("/borrow/1/return")
        _, html, _ = c.req("/books/")
        check("m5 返却2回で在庫が、貸す前(1)より多い 2 になる", "<td>2</td>" in html.split("走れメロス")[1].split("</tr>")[0])
    elif m["id"] == "m6":
        st, _, _ = Client().req("/borrow/")
        check("m6 未ログインでも一覧が 200", st == 200, st)

lab("/api/sandbox/start", {})
print()
print("すべて通過" if not fails else f"NG {len(fails)}件: {fails}")
sys.exit(1 if fails else 0)
