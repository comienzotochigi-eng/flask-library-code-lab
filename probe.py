"""probe.py
「このステップのコードを、今動かすとどうなるか」を調べる。

  ・アプリが起動するか(起動エラーなら、最後の行=原因)
  ・ログイン不要のURLを実際に開いて、結果(200 / 302 で移動 / 404 / 500エラー)を記録する
  ・移動(302)は、最大3回まで追いかける

結果の判定
  ok     … 起動できて、どのURLもエラーにならない
  warn   … 起動はできるが、開くとエラーになるURLがある(例: url_for の名前がまだ無い)
  fail   … 起動できない
"""
import html
import re
import urllib.error
import urllib.request

# エラーの種類 → 初心者向けの説明
HINTS = [
    ("BuildError", "url_for で指定した名前(Blueprint名.関数名)の関数が、まだ存在しません。Blueprint を作っただけでは足りず、その中に関数(route)が必要で、app.py での登録(register_blueprint)も必要です。"),
    ("ModuleNotFoundError", "import しようとしたファイルが、まだありません。ファイルの場所と名前(フォルダ名・ファイル名)を確認します。"),
    ("ImportError", "import しようとしたものが、そのファイルの中にまだありません。名前が合っているか確認します。"),
    ("AttributeError", "存在しない名前を使っています。大文字・小文字や、綴りを確認します。"),
    ("NameError", "まだ定義(import や代入)していない名前を使っています。"),
    ("TemplateNotFound", "render_template で指定した HTML が、templates フォルダの中に見つかりません。"),
    ("SyntaxError", "Python の書き方の誤りです(括弧の閉じ忘れ、コロンの書き忘れなど)。"),
    ("IndentationError", "インデント(行頭の空白)が合っていません。"),
    ("no such table", "テーブルがまだ作られていません。flask db upgrade(または db.create_all())で、テーブルを作ってから動かします。"),
    ("TypeError", "型が合わない計算や呼び出しです(例: 文字列と数値を + でつなぐ)。エラーの行を見て、何と何を組み合わせているか確認します。"),
    ("KeyError", "存在しないキーを指定しています。"),
]


def hint_for(message):
    for key, text in HINTS:
        if key in message:
            return text
    return ""


def _error_from_page(body):
    """Flask(Werkzeug)のデバッグ画面から、エラーの1行説明を取り出す"""
    m = re.search(r"<title>(.*?)</title>", body, re.S)
    if m:
        t = html.unescape(m.group(1)).replace("// Werkzeug Debugger", "").strip()
        if t:
            return t.split("\n")[0][:300]
    return "(エラーの内容を取り出せませんでした)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(base, path):
    """リダイレクトを追わずに1回だけ開く → (status, location, body)"""
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        r = opener.open(base + path, timeout=10)
        return r.status, None, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location"), e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return 0, None, str(e)


def probe_urls(base, urls):
    """urls を順に開く。302 は3回まで追いかけ、途中の様子も返す"""
    results = []
    for url in urls:
        hops, path, err = [], url, ""
        for _ in range(4):
            status, loc, body = fetch(base, path)
            hops.append({"path": path, "status": status})
            if status >= 500 or status == 0:
                err = _error_from_page(body) if status else body
                break
            if 300 <= status < 400 and loc:
                path = loc if loc.startswith("/") else "/" + loc.split("/", 3)[-1]
                continue
            break
        final = hops[-1]["status"]
        results.append({"url": url, "hops": hops, "status": final, "error": err, "hint": hint_for(err) if err else ""})
    return results


def verdict(started, log, results, focus=None):
    """起動できたか・各URLの結果から、ステップ全体の判定を作る。

    focus(そのステップで確かめたいURLのリスト)があれば、判定はそのURLだけで決める。
    それ以外のURLのエラーは、判定には使わず others に分けて表示する(授業と関係ない既存のエラーに惑わされないため)。
    """
    if not started:
        lines = [l for l in log.strip().splitlines() if l.strip()]
        msg = lines[-1] if lines else "(起動のログがありません)"
        return {"state": "fail", "label": "起動できない", "message": msg, "hint": hint_for(msg), "others": []}
    errs = [r for r in results if r["error"]]
    for r in results:   # 確かめたいURLが「見つからない(404)」なら、そのURLの処理がまだ無いということ
        if focus and r["url"] in focus and r["status"] == 404 and not r["error"]:
            r["error"] = "404 Not Found:このURLの処理(route)が、まだ存在しません"
            r["hint"] = "このURLを処理する関数(@app.route や Blueprint の route)が、まだ書かれていないか、登録されていません。"
            errs.append(r)
    main = [r for r in errs if focus is None or r["url"] in focus]
    others = [{"url": r["url"], "error": r["error"], "hint": r["hint"]} for r in errs if r not in main]
    if main:
        b = main[0]
        return {"state": "warn", "label": f"起動はできるが、{b['url']} を開くとエラー", "message": b["error"], "hint": b["hint"],
                "url": b["url"], "others": others}
    return {"state": "ok", "label": "動く" if not others else "動く(ほかのURLにエラーあり)", "message": "", "hint": "", "others": others}
