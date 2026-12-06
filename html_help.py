"""html_help.py
HTML(テンプレート)の1かたまりに、初心者向けの解説を付ける。
  ひとことで言うと → 言葉の説明 → どんなときに使う? → この行の読み方 → 実行の流れ
AI は使わない。行の形から、決まりで作る。
"""
import re

TOKEN = re.compile(r"(\{%.*?%\}|\{\{.*?\}\}|</?[A-Za-z!](?:\{\{.*?\}\}|\{%.*?%\}|[^<>])*>)")
ATTR = re.compile(r"""([\w:-]+)(?:\s*=\s*("(?:\{\{.*?\}\}|[^"])*"|'(?:\{\{.*?\}\}|[^'])*'|[^\s"'>/]+))?""")

# タグ: (何か, 画面でどう見えるか)
TAGS = {
    "!doctype": ("「このファイルは HTML です」という宣言", "画面には何も出ない"),
    "html": ("ページ全体の囲み", "画面には何も出ない(囲むだけ)"),
    "head": ("ページの設定を書く場所", "この中身は、画面の本文には出ない"),
    "meta": ("ページの設定", "画面には出ない"),
    "title": ("ページの題名", "ブラウザのタブに出る"),
    "link": ("CSS(見た目の指定)ファイルの読み込み", "画面には出ない。見た目が変わる"),
    "body": ("画面に表示する中身を書く場所", "この中に書いたものが、画面に出る"),
    "h1": ("いちばん大きい見出し", "大きな太い文字になる"),
    "h2": ("2番目に大きい見出し", "太い文字になる"),
    "h3": ("3番目に大きい見出し", "少し小さい太い文字になる"),
    "p": ("段落(文章のひとまとまり)", "前後にすき間ができる"),
    "div": ("中身をひとまとめにする箱", "見た目は変わらない。中身の前後で改行される"),
    "span": ("文章の一部をひとまとめにする", "見た目は変わらない。改行もされない"),
    "br": ("改行", "ここで行が変わる"),
    "hr": ("区切り線", "横線が引かれる"),
    "a": ("リンク", "押せる文字になる。押すと別のURLへ移動する"),
    "nav": ("移動用リンクをまとめる場所(メニュー)", "見た目は変わらない"),
    "ul": ("箇条書きの全体", "中の項目の頭に、点(・)が付く"),
    "ol": ("番号付き箇条書きの全体", "中の項目の頭に、1. 2. 3. が付く"),
    "li": ("箇条書きの1項目", "1行ずつ並ぶ"),
    "dl": ("「見出しと中身」の組を並べる全体", "見出しと中身が、縦に並ぶ"),
    "dt": ("「見出しと中身」の組の、見出し", "左端に出る"),
    "dd": ("「見出しと中身」の組の、中身", "少し右にずれて出る"),
    "table": ("表の全体", "行と列で並ぶ"),
    "thead": ("表の、見出しの部分", "見た目はほぼ変わらない"),
    "tbody": ("表の、データの部分", "見た目はほぼ変わらない"),
    "tr": ("表の1行", "横1列になる"),
    "th": ("表の見出しのマス", "太い文字で、中央に出る"),
    "td": ("表のデータのマス", "1マス分になる"),
    "form": ("入力した内容をサーバーへ送るための囲み", "囲み自体は見えない。中の入力欄とボタンが出る"),
    "input": ("入力欄やボタン(種類は type で決まる)", "文字の入力欄や、ボタンになる"),
    "label": ("入力欄の名前", "文字が出る。押すと、対応する入力欄を選べる"),
    "textarea": ("複数行を入力する欄", "大きな入力欄になる"),
    "button": ("ボタン", "押せるボタンになる"),
    "select": ("選択欄(プルダウン)", "押すと選択肢が開く"),
    "option": ("選択欄の、選択肢1つ", "選択欄を開くと並ぶ"),
    "img": ("画像", "画像が表示される"),
    "style": ("見た目の指定(CSS)を書く場所", "画面には出ない。見た目が変わる"),
    "script": ("JavaScript(ブラウザで動くプログラム)", "画面には出ない"),
    "header": ("ページの上の部分", "見た目は変わらない"),
    "footer": ("ページの下の部分", "見た目は変わらない"),
    "main": ("ページの中心の部分", "見た目は変わらない"),
}

ATTRS = {
    "class": "見た目の指定(CSS)で使う、まとまりの名前",
    "id": "このタグ1つだけに付ける名前",
    "style": "このタグの見た目を、直接指定する",
    "href": "リンクの移動先",
    "action": "入力した内容の送り先(URL)",
    "method": "送り方。GET=画面を見るとき / POST=入力内容を送るとき(書かないと GET)",
    "novalidate": "ブラウザ自身の入力チェックを止める(チェックは Flask 側で行い、エラー文を出すため)",
    "type": "種類(text=文字入力、submit=送信ボタン など)",
    "name": "送るときの名前。Python 側は、この名前で受け取る",
    "value": "最初から入れておく値(ボタンなら、表示する文字)",
    "placeholder": "入力欄が空のときに、うすく出る案内",
    "for": "どの入力欄の名前かを、その欄の id で指定する",
    "rows": "入力欄の高さ(行の数)",
    "cols": "入力欄の横幅(文字の数のめやす)",
    "border": "表の線を出す",
    "rel": "読み込むファイルとの関係(stylesheet=CSS)",
    "charset": "文字の種類(UTF-8=日本語が文字化けしない指定)",
    "lang": "ページの言語(ja=日本語)",
    "target": "リンクの開き方(_blank=新しいタブ)",
    "src": "読み込むファイルの場所",
    "alt": "画像が出ないときに代わりに出す文字",
    "content": "設定の中身",
    "required": "空のまま送れないようにする指定",
}

TERMS = {
    "tag": "タグ:< > で書く、HTMLの命令。<p> が始まり、</p> が終わり。",
    "attr": "属性:タグの中に 名前=\"値\" の形で書く、追加の指定。",
    "expr": "{{ }}:中に書いた値を、画面に表示する書き方。",
    "stmt": "{% %}:「くり返す」「場合で分ける」などの命令を書く書き方。これ自体は画面に出ない。",
    "macro": "macro(マクロ):何度も使うHTMLに、名前を付けてまとめた「部品」。Python の def で作る関数と、同じ考え方。",
    "arg": "引数:部品や関数を使うときに、かっこの中に入れて渡すもの。",
    "field": "欄(field):forms.py で作った入力欄1つ分。例:form.username。名前(ラベル)・入力欄・エラー文を持っている。",
    "extends": "テンプレートの継承:共通の部分を書いた「土台」のHTMLを用意して、各画面は違う所だけを書くしくみ。",
    "block": "block(ブロック):土台の中に用意する「差し替える場所」。名前で対応させる。",
    "url_for": "url_for:Python の関数の名前から、その URL を作る道具。",
    "blueprint": "Blueprint:URL をグループに分けるしくみ。'books.new' は「books グループの new 関数」。",
    "csrf": "CSRF:別のサイトから、勝手にフォームを送らせる攻撃。合言葉(トークン)を確かめて防ぐ。",
    "filter": "フィルター:値 | 名前 の形で書き、値を加工してから使うしくみ。",
    "flash": "flash:次の画面に1回だけ出すメッセージを、Python 側で預けるしくみ。",
    "current_user": "current_user:いまログインしている人。Flask-Login が用意する。",
    "render": "render_template:Python からテンプレートを呼び出して、HTML を完成させる関数。",
}

# render_field が作る HTML の例(図書館アプリで、ユーザー名の欄を空のまま送信したとき。確認済み)
RENDERED = """{{ render_field(form.username) }} の1行が、次の HTML になる(ユーザー名を空のまま送信したとき。確認済み)

【名前(ラベル)の部分】
<dt><label for="username">ユーザー名：</label></dt>

【入力欄の部分】
<dd><input id="username" name="username" required type="text" value=""></dd>

【エラー文の部分】
<ul class="text-danger">
    <li>ユーザー名は必須入力です</li>
</ul>

画面を開いただけのときは、<ul> から </ul> は出ない。"""

# 実行の流れで使う例の値(教材ごと)
LOOPS = {
    ("library_app", "books"): ["吾輩は猫である(book_id 1)", "走れメロス(book_id 2)", "銀河鉄道の夜(book_id 3)"],
    ("library_app", "users"): ["山田太郎(user_id 1)", "佐藤花子(user_id 2)"],
    ("library_app", "borrows"): ["貸出1(borrows_id 1)"],
    ("library_app", "field.errors"): ["'ユーザー名は必須入力です'"],
    ("memo_app", "memos"): ["メモ「買い物」(id 1)", "メモ「会議」(id 2)"],
}
KNOWN = {
    "book.book_id": "1", "book.title": "吾輩は猫である", "user.user_id": "1", "user.name": "山田太郎",
    "borrow.borrows_id": "1", "borrow.user.name": "山田太郎", "borrow.book.title": "吾輩は猫である",
    "memo.id": "1", "memo.title": "買い物",
}
FIELD_NAMES = {"username": "ユーザー名", "password": "パスワード", "title": "タイトル", "content": "内容", "author": "著者",
               "genre": "ジャンル", "stock": "在庫", "name": "名前", "email": "メール", "user_id": "利用者", "book_id": "本"}


def routes(files):
    """Python のコードから、'books.new' → '/books/new' の対応を作る"""
    prefix, out = {}, {}
    for path, src in files.items():
        if not path.endswith(".py"):
            continue
        code = "\n".join(l for l in src.replace("\r\n", "\n").split("\n") if not l.lstrip().startswith("#"))
        for var, name, rest in re.findall(r"(\w+)\s*=\s*Blueprint\(\s*['\"](\w+)['\"](.*)", code):
            m = re.search(r"url_prefix\s*=\s*['\"]([^'\"]*)", rest)
            prefix[var] = (name, m.group(1) if m else "")
    for var, p in re.findall(r"register_blueprint\(\s*(\w+)\s*,\s*url_prefix\s*=\s*['\"]([^'\"]*)", "\n".join(files.values())):
        if var in prefix:
            prefix[var] = (prefix[var][0], p)
    for path, src in files.items():
        if not path.endswith(".py"):
            continue
        waiting = []
        for line in src.replace("\r\n", "\n").split("\n"):
            m = re.match(r"\s*@(\w+)\.route\(\s*['\"]([^'\"]*)", line)
            if m:
                waiting.append((m.group(1), m.group(2)))
                continue
            d = re.match(r"\s*def\s+(\w+)", line)
            if d and waiting:
                for var, url in waiting:
                    name, pre = prefix.get(var, ("", ""))
                    out.setdefault(f"{name}.{d.group(1)}" if name else d.group(1), (pre + url, path))
                waiting = []
    return out


class _Guide:
    def __init__(self, lesson, path, files):
        self.lesson, self.path, self.files = lesson, path, files
        self.routes = routes(files)
        self.terms, self.read, self.why, self.flow, self.result = [], [], [], [], []
        self.without = []

    def term(self, *keys):
        for k in keys:
            if TERMS[k] not in self.terms:
                self.terms.append(TERMS[k])

    def users_of(self, name):
        pat = re.compile(r"\{\{\s*" + re.escape(name) + r"\(")
        return sorted(p.replace("templates/", "", 1) for p, s in self.files.items()
                      if p.endswith(".html") and p != self.path and pat.search(s))

    # ---- url_for
    def url(self, expr):
        m = re.search(r"url_for\(\s*['\"]([\w.]+)['\"]\s*(?:,\s*(.*?))?\)", expr)
        if not m:
            return None
        end, args = m.group(1), m.group(2) or ""
        self.term("url_for")
        kw = dict(re.findall(r"(\w+)\s*=\s*([^,]+)", args))
        if end == "static":
            f = kw.get("filename", "").strip("'\" ")
            return f"/static/{f}", f"static フォルダの {f} の場所"
        if "." in end:
            self.term("blueprint")
            bp, func = end.split(".", 1)
            who = f"{bp} グループの {func} 関数"
        else:
            who = f"{end} 関数"
        if end not in self.routes:
            return None, f"{who} のURL"
        url, src = self.routes[end]
        notes = []
        for k, v in kw.items():
            v = v.strip()
            sample = v.strip("'\"") if re.fullmatch(r"\d+|'[^']*'|\"[^\"]*\"", v) else KNOWN.get(v)
            hit = re.search(r"<(?:\w+:)?" + k + r">", url)
            if hit and sample:
                if not v.strip("'\"").isdigit():
                    notes.append(f"{v} が {sample} の場合")
                url = url.replace(hit.group(0), sample)
            elif hit:
                notes.append(f"{hit.group(0)} の部分には、{v} の値が入る")
            else:                       # URL に場所が無い引数は、? の後ろに付く
                url += ("&" if "?" in url else "?") + f"{k}={sample or v}"
        tail = f"({'、'.join(notes)})" if notes else ""
        return url + tail, f"{who}({src})のURL"

    # ---- {{ }}
    def expr(self, e):
        """{{ e }} の意味(短い説明)を返して、必要な解説をためる"""
        self.term("expr")
        u = self.url(e)
        if u:
            url, who = u
            self.read.append(f"{{{{ {e} }}}}\n    {who}を作る" + (f" → {url}" if url else ""))
            self.why.append("URL を直接書かずに url_for を使うと、あとで URL を変えても、HTML を直さなくてよい。")
            return url or who
        m = re.match(r"(\w+)\((.*)\)\s*$", e)
        if m and m.group(1) == "render_field":
            args = [a.strip() for a in m.group(2).split(",")]
            fname = args[0].split(".")[-1]
            label = FIELD_NAMES.get(fname, fname)
            extra = args[1:]
            self.term("macro", "arg", "field")
            self.read.append(f"render_field(…)\n    _formhelpers.html で作った部品の名前。呼び出すと、部品の中のHTMLが作られる")
            self.read.append(f"{args[0]}\n    部品に渡す欄。部品の中では、field という名前になる")
            if extra:
                self.read.append(f"{', '.join(extra)}\n    入力欄に追加する指定(部品の中の **kwargs で受け取る)")
            self.why.append("1つの入力欄に必要な「名前(ラベル)・入力欄・エラー文」を、この1行でまとめて出すため。欄の数だけ、同じHTMLを書かなくてすむ。")
            self.flow += [f"① {{{{ render_field({', '.join(args)}) }}}} を実行する   ← field に {args[0]} が入る",
                          f"② 部品の中で、field.label を出す            ← {label}の欄の名前が出る",
                          "③ 部品の中で、field(…) を出す               ← 入力欄が出る",
                          "④ field.errors にエラー文があれば、出す     ← 画面を開いただけのときは、空なので何も出ない",
                          "⑤ できたHTMLが、この行の場所に入る"]
            self.without.append(f"この行が無いと、{label}の欄が、画面に出ない。")
            return f"{label}の欄({args[0]})の「名前・入力欄・エラー文」を、まとめて表示する"
        if re.match(r"form\.hidden_tag\(\)", e) or e == "form.csrf_token":
            self.term("csrf")
            self.read.append(f"{{{{ {e} }}}}\n    画面に見えない入力欄を作り、合言葉(CSRFトークン)を入れる")
            self.why.append("POST で送るフォームには必要。合言葉が無いと、Flask-WTF のチェックが失敗する。")
            self.flow += ["① 画面を作るとき、合言葉の入った、見えない欄ができる",
                          "② 送信ボタンを押すと、入力内容と一緒に、合言葉も送られる",
                          "③ validate_on_submit() が、合言葉を確かめる   ← 合えば先へ進む"]
            self.without.append("この行が無いと、合言葉が送られないので validate_on_submit() が False になる。同じ画面が出るだけで、登録などが行われない。")
            return "見えない欄(CSRF対策の合言葉)を入れる"
        if e == "field.label":
            self.term("field")
            self.read.append("{{ field.label }}\n    field(受け取った欄)の、名前の部分を出す。forms.py で書いた文字が使われる")
            self.flow += ["① field に form.username が入っているとき",
                          "② field.label   ← forms.py のラベル「ユーザー名：」を、<label> タグにしたものが出る"]
            return "受け取った欄の、名前(ラベル)を表示する"
        if re.match(r"field\(\*\*kwargs\)", e):
            self.term("field", "filter")
            self.read += ["field( )\n    欄に かっこ を付けると、入力欄のHTML(<input …> など)が作られる",
                          "**kwargs\n    部品を呼ぶときに追加で渡された指定(例:rows=5)を、そのまま入力欄に渡す",
                          "| safe\n    「このHTMLは、文字にせず、HTMLのまま出してよい」という指定"]
            self.flow += ["① render_field(form.content, rows=5) と呼ばれたとき   ← field に欄、kwargs に {'rows': 5} が入る",
                          "② field(**kwargs)   ← field(rows=5) と同じ。高さ5行の指定が付いた入力欄が出る",
                          "追加の指定が無いとき   ← kwargs は {} (空)。普通の入力欄が出る"]
            return "受け取った欄の、入力欄そのものを表示する"
        m = re.match(r"form\.(\w+)(\.label|\(.*\)|\.data)?\s*$", e)
        if m:
            name, tail = m.group(1), m.group(2) or ""
            self.term("field")
            if name == "submit":
                mean = "送信ボタンを表示する"
            elif tail == ".label":
                mean = f"{name} 欄の名前(ラベル)を表示する"
            elif tail == ".data":
                mean = f"{name} 欄に入力された値を表示する"
            else:
                mean = f"{name} の入力欄を表示する"
            self.read.append(f"{{{{ {e} }}}}\n    form はこの画面に渡されたフォーム。{mean}")
            return mean
        if e == "super()":
            self.term("block")
            self.read.append("{{ super() }}\n    土台の、同じ名前のブロックの中身を、ここに出す")
            return "土台に書いてある中身も、ここに出す"
        m = re.match(r"(.+?)\s*\|\s*(\w+)(\(.*\))?$", e)
        if m:
            self.term("filter")
            what = {"first": "最初の1つを取り出す", "last": "最後の1つを取り出す", "join": "かっこの中の文字をはさんで、1つの文字につなぐ",
                    "length": "個数を数える", "random": "どれか1つを選ぶ", "upper": "大文字にする", "safe": "HTMLのまま出す",
                    "truncate": "長い文章を、途中で切る"}.get(m.group(2), f"{m.group(2)} という加工をする")
            self.read.append(f"{{{{ {e} }}}}\n    {m.group(1)} の値に、「{what}」を行ってから表示する")
            return f"{m.group(1)} を加工して表示する({what})"
        if e.startswith("current_user"):
            self.term("current_user")
            mean = "ログイン中の人の名前を表示する" if e.endswith("name") else "ログイン中の人の情報を表示する"
        elif e == "message":
            self.term("flash")
            mean = "預かったメッセージを1つ表示する"
        elif e == "error":
            mean = "エラー文を1つ表示する"
        elif re.fullmatch(r"[\w.]+", e) and "." in e:
            head, tail = e.rsplit(".", 1)
            mean = f"{head} の {tail} の値を表示する"
        else:
            mean = f"{e} の値を表示する"
        sample = f"(例:{KNOWN[e]})" if e in KNOWN and self.lesson in ("library_app", "memo_app") else ""
        self.read.append(f"{{{{ {e} }}}}\n    {mean}{sample}")
        return mean + sample

    # ---- {% %}
    def stmt(self, s):
        self.term("stmt")
        word, _, rest = s.partition(" ")
        rest = rest.strip()
        if word == "macro":
            m = re.match(r"(\w+)\s*\((.*)\)", rest)
            name, args = (m.group(1), m.group(2)) if m else (rest, "")
            self.term("macro", "arg")
            self.read += [f"macro\n    「ここから部品を作る」という命令",
                          f"{name}\n    部品の名前。この名前で呼び出す",
                          f"({args})\n    部品を使うときに受け取るもの(引数)。部品の中では {args} という名前で使う",
                          "{% endmacro %}\n    ここまでが部品の中身、という終わりの印"]
            used = self.users_of(name)
            if name == "render_field":
                self.term("field")
                self.why += ["入力画面では、欄ごとに「名前(ラベル)・入力欄・エラー文」の3つを書く。欄が増えると、同じHTMLを何度も書くことになる。",
                             "部品にしておくと、1つの欄が {{ render_field(form.username) }} の1行で書ける。見た目を直すときも、この部品の1か所だけでよい。"]
                if self.lesson == "library_app":      # 実際に動かして確認した出力
                    self.result.append(RENDERED)
                self.flow += ['① 使う画面で {% from "_formhelpers.html" import render_field %}   ← 部品を読み込む',
                              "② {{ render_field(form.username) }} を実行する                ← field に、ユーザー名の欄が入る",
                              "③ 部品の中身が、上から順に作られる                             ← 名前 → 入力欄 → エラー文(あれば)",
                              "④ {{ render_field(form.password) }} を実行する                ← 今度は field に、パスワードの欄が入る。同じ部品がもう一度動く"]
            else:
                self.why.append("同じ形のHTMLを何か所にも書くときに、1回だけ書いて、名前で呼び出すため。")
                self.flow += [f"① 画面側で {{{{ {name}(…) }}}} と呼び出す   ← かっこの中の値が、{args} に入る",
                              "② 部品の中身が作られて、呼び出した場所に入る"]
            if used:
                self.why.append("この部品を使っているファイル:" + "、".join(used))
            self.without.append(f"{name} という名前の部品が無いと、読み込んで使う画面が UndefinedError になる。")
            return f"{name} という名前の「HTMLの部品(マクロ)」を、ここから作り始める。この行だけでは、画面に何も出ない"
        if word == "for":
            m = re.match(r"(.+?)\s+in\s+(.+)", rest)
            var, seq = (m.group(1), m.group(2)) if m else (rest, "")
            self.read += [f"for\n    「くり返す」という命令", f"{var}\n    1回ごとに、取り出した1つが入る名前", f"in {seq}\n    取り出す元(複数のデータの集まり)",
                          "{% endfor %}\n    ここまでを、くり返す"]
            if seq == "get_flashed_messages()":
                self.term("flash")
                self.why.append("Python 側で flash() に預けたメッセージを、全部画面に出すため。")
                items = ["'本を削除しました'"] if self.lesson == "library_app" else ["預けたメッセージ"]
                mean = "預かったメッセージ"
            else:
                self.why.append("データの件数は、そのときで変わる。1件分の形を1回書けば、件数の分だけ同じ形で表示できる。")
                items = LOOPS.get((self.lesson, seq), [f"{seq} の1つ目", f"{seq} の2つ目"])
                mean = seq
            self.flow += [f"{i + 1}周目:{var} に {x} が入る   ← {{% endfor %}} までを1回表示" for i, x in enumerate(items)]
            self.flow += ["全部取り出したら、{% endfor %} の次の行へ進む", f"{mean} が1件も無いとき   ← 中は1回も表示されない"]
            return f"{seq} の中身を1つずつ {var} に取り出して、{{% endfor %}} までをくり返す"
        if word in ("if", "elif"):
            self.read += [f"{word}\n    " + ("「もし〜なら」という命令" if word == "if" else "「そうでなく、もし〜なら」という命令"),
                          f"{rest}\n    調べる条件", "{% endif %}\n    条件で分ける部分の終わり"]
            eq = re.fullmatch(r"(.+?)\s*==\s*(.+)", rest)
            if rest == "current_user.is_authenticated":
                cond = "ログインしている"
            elif rest == "field.errors":
                cond = "この欄にエラー文がある"
            elif eq and eq.group(2) == "[]":
                cond = f"{eq.group(1)} が空(1件も無い)"
            elif eq:
                cond = f"{eq.group(1)} が {eq.group(2)} と同じ"
            elif re.fullmatch(r"[\w.]+", rest):
                cond = f"{rest} に中身がある"
            else:
                cond = f"{rest} が成り立つ"
            if rest.startswith("current_user"):
                self.term("current_user")
            self.why.append("場合によって、画面に出す内容を変えるため。")
            self.flow += [f"条件が成り立つ({cond})   ← 次の行から {{% else %}} / {{% elif %}} / {{% endif %}} の手前までを表示する",
                          "条件が成り立たない   ← その部分は表示しないで、飛ばす"]
            before = "上の条件に合わず、" if word == "elif" else ""
            return f"{before}「{cond}」ときだけ、下の部分を画面に出す"
        if word == "else":
            self.read.append("else\n    「どの条件にも合わないとき」という区切り")
            return "上の条件に合わないときの表示を、ここから書く"
        if word == "extends":
            base = rest.strip("'\"")
            self.term("extends", "block")
            self.read += ["extends\n    「このHTMLを土台にする」という命令", f"{base}\n    土台のファイル"]
            self.why.append("題名やメニューのような共通の部分は土台に1回だけ書き、各画面では違う所だけを書くため。")
            self.flow += ["① Python が render_template でこの画面を表示する", f"② この行を見て、{base} を土台として読み込む",
                          "③ 土台の block の場所に、このファイルの同じ名前の block の中身を入れる", "④ 完成した1枚のHTMLを、ブラウザに返す"]
            self.without.append(f"エラーにはならないが、{base} に書いた共通の部分(<html> やメニューなど)が出なくなる。")
            return f"このページは {base} を土台にして作る"
        if word == "block":
            name = rest.split()[0] if rest else ""
            self.term("block", "extends")
            self.read += ["block\n    「差し替える場所」を示す命令", f"{name}\n    場所の名前。土台と各画面で、同じ名前を使う", "{% endblock %}\n    この場所の終わり"]
            base = not re.search(r"\{%-?\s*extends\b", self.files.get(self.path, ""))
            self.why.append("土台と各画面をつなぐため。名前が違うと、中身が入らない。")
            if base:
                return f"土台の中に「{name}」という名前の場所を用意する。各画面で書いた中身が、ここに入る"
            self.without.append("土台と違う名前にすると、エラーにはならないが、この中身が画面に出ない。")
            return f"土台の「{name}」の場所に入れる中身を、ここから書き始める"
        if word == "from":
            m = re.match(r"['\"]([^'\"]+)['\"]\s+import\s+(.+)", rest)
            f, names = (m.group(1), m.group(2)) if m else (rest, "")
            self.term("macro")
            self.read += [f"from \"{f}\"\n    部品が書いてあるファイル", f"import {names}\n    使いたい部品の名前"]
            self.why.append("別のファイルで作った部品は、読み込んでからでないと、この画面で使えない。")
            self.flow += [f"① この行で {names} を読み込む", f"② このあとの {{{{ {names}(…) }}}} で、部品を使える"]
            self.without.append(f"この行が無いまま {names}( ) を使うと、UndefinedError: '{names}' is undefined になる。")
            return f"{f} に作ってある部品 {names} を、この画面で使えるようにする"
        if word == "include":
            f = rest.strip("'\"")
            self.read.append(f"include {f}\n    {f} の中身を、この場所にそのまま入れる")
            return f"{f} の中身を、この場所に入れる"
        if word == "filter":
            self.term("filter")
            self.read += [f"filter {rest}\n    下の部分に「{rest}」という加工をする", "{% endfilter %}\n    加工する部分の終わり"]
            return f"{{% endfilter %}} までの文字に、{rest} という加工をする"
        if word.startswith("end"):
            opener = word[3:]
            label = {"macro": "部品(マクロ)の中身", "for": "くり返す部分", "if": "条件で分ける部分", "block": "ブロックの中身",
                     "filter": "加工する部分", "with": "値を使える範囲"}.get(opener, opener)
            self.read.append(f"{word}\n    {{% {opener} … %}} と、2つで1組。{label}は、ここまで")
            self.why.append(f"どこまでが{label}かを示すため。")
            self.without.append("書き忘れると、テンプレートの文法エラー(TemplateSyntaxError)になって、画面が出ない。")
            return f"{label}は、ここで終わり({{% {opener} %}} と対になる印)"
        self.read.append(f"{{% {s} %}}\n    テンプレートへの命令")
        return f"{word} という命令を実行する"

    # ---- タグ
    def tag(self, t):
        m = re.match(r"<\s*(/?)\s*(!?[A-Za-z][\w-]*)(.*?)/?>$", t, re.S)
        if not m:
            return None
        close, name, body = m.group(1), m.group(2).lower(), m.group(3)
        self.term("tag")
        what, look = TAGS.get(name, (f"{name} というタグ", ""))
        if close:
            self.read.append(f"</{name}>\n    <{name}> で始めた「{what}」の終わり")
            return {"name": name, "close": True, "what": what}
        self.read.append(f"<{name}>\n    {what}" + (f"。{look}" if look else ""))
        attrs = {}
        if name != "!doctype":
            bare = re.sub(r"\{%.*?%\}", " ", body)
            for a in ATTR.finditer(bare):
                key, val = a.group(1).lower(), (a.group(2) or "").strip("\"'")
                attrs[key] = val
                self.term("attr")
                mean = ATTRS.get(key, "追加の指定")
                self.read.append(f"{key}" + (f'="{val}"' if a.group(2) else "") + f"\n    {mean}")
        return {"name": name, "close": False, "what": what, "look": look, "attrs": attrs}


def explain(text, lesson, path, files):
    """text: テンプレートの1かたまり(コメントを除いたもの)。→ {"summary": 一言, "sections": [[見出し, 本文], ...]}"""
    g = _Guide(lesson, path, files)
    parts = [p.strip() for p in TOKEN.split(text) if p.strip()]
    stmts, exprs, tags, words, resolved = [], [], [], [], {}
    for p in parts:
        if p.startswith("{%"):
            stmts.append(g.stmt(p[2:-2].strip(" -")))
        elif p.startswith("{{"):
            e = p[2:-2].strip(" -")
            resolved[p] = g.expr(e)
            exprs.append(resolved[p])
        elif p.startswith("<"):
            info = g.tag(p)
            if info:
                tags.append(info)
                # 属性の中の {{ url_for(...) }} も説明する
                for e in re.findall(r"\{\{\s*(.*?)\s*\}\}", p):
                    resolved[info["name"]] = g.expr(e)
                for e in re.findall(r"\{%\s*(.*?)\s*%\}", p):
                    g.stmt(e)
        else:
            words.append(p)
            g.read.append(f"{p}\n    この文字が、そのまま画面に出る")

    opened = [t for t in tags if not t["close"]]
    link = next((t for t in opened if t["name"] == "a"), None)
    if parts and parts[0].startswith("{%"):
        summary = stmts[0]
    elif link:
        inner = re.search(r"<a\s(?:\{\{.*?\}\}|\{%.*?%\}|[^<>])*>(.*?)(?:</a>|$)", text)
        label = (inner.group(1).strip() if inner else "") or "リンク"
        to = resolved.get("a") or link["attrs"].get("href", "")
        summary = f"「{label}」という、押せるリンクを作る。押すと {to} へ移動する"
        g.flow += [f"① 画面に「{label}」が出る", f"② 押すと、ブラウザが {to} を要求する", "③ その URL に対応する Python の関数が動き、次の画面が返る"]
    elif opened and opened[0]["name"] == "form":
        a = opened[0]["attrs"]
        method = (a.get("method") or "GET").upper()
        to = resolved.get("form") or a.get("action") or "いまと同じURL"
        summary = f"入力フォームを始める。送信ボタンを押すと、{to} へ、{method} で送る"
        g.why.append("入力欄と送信ボタンは、<form> と </form> の間に書く。外に書いたものは、一緒に送られない。")
        if method == "POST":
            g.without.append('method="POST" が無いと、GET で送られる。Python 側は送信(POST)と判断しないので、登録などが行われない。')
        g.flow += ["① 画面で入力して、送信ボタンを押す", f"② ブラウザが、入力内容を {to} へ {method} で送る", "③ その URL の Python の関数が動き、入力内容を受け取る"]
    elif exprs and opened:
        t = opened[0]
        summary = f"{' / '.join(exprs)}。表示する場所は、<{t['name']}>({t['what']})の中"
    elif exprs:
        summary = " / ".join(exprs)
        if words:
            summary = "・".join(f"「{w}」" for w in words) + "という文字と一緒に、" + summary
    elif opened and opened[0]["name"] == "input":
        a = opened[0]["attrs"]
        kind, name, value = a.get("type", "text").lower(), a.get("name", ""), a.get("value", "")
        if kind in ("submit", "button"):
            summary = (f"「{value}」と書かれた" if value else "") + ("送信ボタンを作る。押すと、フォームの入力内容を送る" if kind == "submit" else "ボタンを作る")
        elif kind == "hidden":
            summary = "画面に見えない入力欄を作る。値は、フォームと一緒に送られる"
        else:
            label = {"text": "文字", "password": "パスワード(入力した文字は隠れる)", "email": "メールアドレス", "number": "数字",
                     "date": "日付", "checkbox": "チェック", "radio": "どれか1つを選ぶ丸"}.get(kind, kind)
            summary = f"{label}の入力欄を作る" + (f"。送るときの名前は {name}" if name else "")
    elif opened:
        t = opened[0]
        if words:
            summary = f"「{' '.join(words)}」を、{t['what']}として表示する"
        else:
            summary = f"{t['what']}" + ("を入れる" if t["name"] in ("br", "hr") else "を、ここから始める" if t["name"] not in ("meta", "link", "input", "img", "!doctype") else "を書く")
    elif tags:
        summary = f"{tags[0]['what']}は、ここで終わり"
    else:
        summary = "この文字を、そのまま画面に表示する"

    sections = []
    if g.terms:
        sections.append(["言葉の説明", "\n".join("・" + t for t in g.terms)])
    if g.why:
        sections.append(["どんなときに使う?・なぜ必要?", "\n".join("・" + w for w in dict.fromkeys(g.why))])
    if g.without:
        sections.append(["無いと、どうなるか", "\n".join("・" + w for w in dict.fromkeys(g.without))])
    if g.result:
        sections.append(["できあがるHTML", "\n".join(g.result)])
    if g.read:
        sections.append(["この行の読み方", "\n".join(dict.fromkeys(g.read))])
    if g.flow:
        sections.append(["実行の流れ", "\n".join(g.flow)])
    return {"summary": summary, "sections": sections}
