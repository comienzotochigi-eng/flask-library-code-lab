"""navi.py
「書くサポート」の中身を作る。
  ・正解のコードを、1文ずつ(Python は論理行、HTML はタグ1つ分)の「かたまり」に分ける
  ・かたまりごとに、何を書いているか(種類)・役割・書く場所を付ける。解説はコメントから取り出す
  ・自分のコードと比べて、書けた/書きかけ/違う/字下げ違い/まだ を判定する
AI は使わない。結果はいつも同じになる。
"""
import ast
import io
import re
import tokenize
from difflib import SequenceMatcher

from steps import code_lines

# ---------------------------------------------------------------- 行をそろえる(空白・引用符・コメントの違いは無視)
PY_TOK = re.compile(r'''("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(#.*)|(\s+)|(\w+)|(.)''')
HTML_COMMENT = re.compile(r"\{#.*?#\}|<!--.*?-->")
JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}")


def norm(path, line):
    if path.endswith(".py"):
        out, word = [], False
        for m in PY_TOK.finditer(line):
            s, comment, space, w, other = m.groups()
            if comment:
                break
            if space:
                continue
            if w:
                if word:
                    out.append(" ")
                out.append(w)
                word = True
                continue
            if s and s[0] == '"' and "'" not in s:
                s = "'" + s[1:-1] + "'"
            out.append(s or other)
            word = False
        return "".join(out)
    t = HTML_COMMENT.sub("", line)
    t = JINJA.sub(lambda m: m.group(0)[:2] + m.group(0)[2:-2].replace('"', "'").strip() + m.group(0)[-2:], t)
    return re.sub(r">\s+<", "><", re.sub(r"\s+", " ", t)).strip()


def shown(path, line):
    """画面に出す行(行の後ろのコメントは消す。打ち込むのはコードだけでよい)"""
    if path.endswith(".py"):
        for m in PY_TOK.finditer(line):
            if m.group(2):
                return line[:m.start()].rstrip()
        return line.rstrip()
    return HTML_COMMENT.sub("", line).rstrip()


def indent_of(line):
    t = line.expandtabs(4)
    return len(t) - len(t.lstrip())


def lines_of(path, src):
    """コードの行 [(行番号, 文字列)] と、行番号→コメント"""
    lines, notes = code_lines(path, src)
    return [(n, t) for n, t in lines if norm(path, t)], {int(k): v for k, v in notes.items()}


# ---------------------------------------------------------------- かたまりに分ける
def _logical_ranges(src):
    ranges, start = [], None
    skip = (tokenize.NL, tokenize.COMMENT, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER, tokenize.ENCODING)
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type == tokenize.NEWLINE:
                if start is not None:
                    ranges.append((start, tok.start[0]))
                start = None
            elif tok.type not in skip and start is None:
                start = tok.start[0]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return ranges


def _split(path, lines, source):
    """[(行番号, 文字列)] → かたまり [[index, ...], ...]"""
    if path.endswith(".py"):
        owner = {}
        for k, (a, b) in enumerate(_logical_ranges("\n".join(source))):
            for n in range(a, b + 1):
                owner[n] = k
        groups, last = [], object()
        for i, (n, _) in enumerate(lines):
            key = owner.get(n, ("line", n))
            if key == last:
                groups[-1].append(i)
            else:
                groups.append([i])
            last = key
        return groups
    groups, open_ = [], False
    for i, (_, t) in enumerate(lines):
        if open_:
            groups[-1].append(i)
        else:
            groups.append([i])
        text = " ".join(norm(path, lines[j][1]) for j in groups[-1])
        bare = JINJA.sub("", text)                       # {{ }} の中の > は、タグの終わりに数えない
        open_ = path.endswith(".html") and (
            text.count("{{") > text.count("}}") or text.count("{%") > text.count("%}")
            or bool(re.search(r"<[A-Za-z!/][^<>]*$", bare))) and len(groups[-1]) < 12
    return groups


# ---------------------------------------------------------------- 何を書いているか
def _py_kind(text, stack, path):
    t = text.strip()
    in_class = next((s for s in reversed(stack) if s.startswith("class ")), "")
    m = re.match(r"from\s+([\w.]+)\s+import\s+(.+)", t)
    if m:
        names = m.group(2).strip("() ").rstrip(",")
        return ("import(部品の読み込み)", f"{m.group(1)} から {names or '次の部品'} を読み込む",
                "ほかのファイルやライブラリにある部品を、このファイルで、名前で使えるようにする")
    m = re.match(r"import\s+(.+)", t)
    if m:
        return ("import(部品の読み込み)", f"{m.group(1)} を読み込む", "ほかの部品を、このファイルで使えるようにする")
    m = re.match(r"@[\w.]*\.route\(\s*['\"]([^'\"]*)", t)
    if m:
        return ("デコレータ(URLの指定)", f"URL「{m.group(1)}」と、すぐ下の関数を結びつける", "この URL が開かれたとき、下の関数が動くようにする")
    if t.startswith("@login_required"):
        return ("デコレータ(ログイン必須)", "すぐ下の関数を、ログインした人だけが使えるようにする", "ログインしていない人が来たら、関数を動かさない")
    if t.startswith("@"):
        return ("デコレータ", f"{t[1:].split('(')[0]} を、すぐ下の関数に付ける", "下の関数に、機能や登録を足す印")
    m = re.match(r"class\s+(\w+)\s*(?:\((.*)\))?\s*:", t)
    if m:
        name, base = m.group(1), m.group(2) or ""
        if "Model" in base:
            return ("クラスの定義(テーブルの設計図)", f"{name} という表の設計図を作り始める", "この下に書く列が、データベースの表の列になる")
        if "Form" in base:
            return ("クラスの定義(入力フォームの設計図)", f"{name} というフォームを作り始める", "この下に書くものが、画面の入力欄とチェックになる")
        return ("クラスの定義", f"{name} という設計図を作り始める" + (f"({base} を引き継ぐ)" if base else ""), "関係する値と関数を、1つの名前にまとめる")
    m = re.match(r"(?:async\s+)?def\s+(\w+)\s*\((.*)", t)
    if m:
        name = m.group(1)
        if name == "__init__":
            return ("メソッドの定義(最初に動く)", "__init__ を作り始める", "オブジェクトを作ったときに、最初に動く。値の準備をする")
        if name.startswith("validate_") and in_class:
            return ("メソッドの定義(入力チェック)", f"{name} を作り始める", f"入力欄「{name[9:]}」の値を調べる。フォームのチェックのときに、自動で呼ばれる")
        if in_class:
            return ("メソッドの定義", f"{name} という、クラスの中の関数を作り始める", "この下に字下げして書いた処理が、呼ばれたときに動く")
        return ("関数の定義", f"{name} という関数を作り始める", "この下に字下げして書いた処理が、呼ばれたときに動く")
    if t.startswith("__tablename__"):
        return ("テーブル名の指定", "データベースでの表の名前を決める", "この名前で、表が作られる")
    m = re.match(r"(\w+)\s*(?::\s*[^=]+)?=\s*(.+)", t)
    if m:
        name, right = m.group(1), m.group(2)
        if re.match(r"db\.Column\(", right):
            return ("列の定義", f"表に「{name}」という列を作る", "かっこの中で、データの型と、決まり(主キー・空を許すか など)を指定する")
        if re.match(r"db\.relationship\(", right):
            return ("表どうしのつながり", f"「{name}」で、相手の表の行をたどれるようにする", "オブジェクト.名前 で、つながった相手を取り出せる")
        if in_class and re.match(r"\w*Field\(", right):
            return ("入力欄の定義", f"フォームに「{name}」という欄を作る", "かっこの中で、ラベルと、入力チェックのルールを指定する")
        if right.startswith("Flask("):
            return ("アプリ本体の作成", f"Flask アプリを作って、{name} に入れる", "URL・設定・部品は、すべてこの app に結びつける")
        if right.startswith("Blueprint("):
            return ("Blueprint の作成", f"URL のまとまりを作って、{name} に入れる", "機能ごとに URL を分けて、あとで app に登録する")
        if right.startswith("SQLAlchemy("):
            return ("データベースの道具の作成", f"{name} を作る", "列の定義や、保存・検索は、この db を通して行う")
        if re.search(r"\.query\b|db\.session\.(get|execute|scalars)|get_or_404\(", right):
            return ("データベースの検索", f"データベースから取り出して、{name} に入れる", "データベースから、条件に合うデータを取り出す")
        if re.match(r"[A-Z]\w*Form\(", right):
            return ("フォームの用意", f"フォームを作って、{name} に入れる", "送られてきた入力は、この中に入る")
        if in_class and name.isupper():
            return ("設定の値", f"設定「{name}」を決める", "アプリやライブラリが、この名前の値を読んで動く")
        return ("変数に入れる(代入)", f"{name} に値を入れる", "右側の結果に名前を付けて、あとで使えるようにする")
    rules = [
        (r"if\s+__name__\s*==", "実行の入口", "このファイルを直接実行したときだけ、下を動かす", "import されたときには、動かないようにする"),
        (r"if\s", "条件分岐(if)", "条件が合うときだけ、下の字下げした部分を動かす", "場合によって、処理を分ける"),
        (r"elif\s", "条件分岐(elif)", "前の条件に合わず、この条件に合うときに動かす", "分け方を増やす"),
        (r"else\s*:", "条件分岐(else)", "ここまでの条件に合わないときに動かす", "残りの場合の処理を書く"),
        (r"for\s", "くり返し(for)", "中身を1つずつ取り出して、下を何回も動かす", "複数のデータを、順に処理する"),
        (r"while\s", "くり返し(while)", "条件が合う間、下をくり返す", "回数が決まっていないくり返し"),
        (r"with\s+\w+\.app_context\(\)", "アプリの文脈(with)", "この中では、どのアプリの処理かが分かる状態にする", "リクエストの外で、データベースなどを使うために必要になる"),
        (r"with\s", "with", "この中だけで使うものを準備して、終わったら片付ける", "後片付けを忘れないようにする"),
        (r"try\s*:", "エラーへの備え(try)", "下の処理で、エラーが起きるかもしれないと宣言する", "except で受け止められるようにする"),
        (r"except\b", "エラーの受け止め(except)", "指定のエラーが起きたときに、下を動かす", "アプリが止まらないようにする"),
        (r"return\s+render_template\(", "画面を返す(return)", "テンプレート(HTML)を使って、画面を作って返す", "ブラウザに表示される内容になる"),
        (r"return\s+redirect\(", "別のURLへ移動(return)", "ブラウザに、指定の URL へ移るように返す", "保存などのあと、別の画面に移る"),
        (r"return\b", "戻り値を返す(return)", "結果を、呼んだ側に返して、この関数を終える", "呼んだ側が、結果を受け取れるようにする"),
        (r"raise\b", "エラーを起こす(raise)", "ここで処理を止めて、エラーを知らせる", "問題があることを、呼んだ側に伝える"),
        (r"db\.session\.add", "保存の予約", "追加するデータを、いったんためる", "このあと commit すると、保存される"),
        (r"db\.session\.delete", "削除の予約", "削除するデータを指定する", "このあと commit すると、削除される"),
        (r"db\.session\.commit", "データベースに確定", "ためた変更を、まとめて保存する", "追加・変更・削除が、実際に反映される"),
        (r"db\.create_all", "表を作る", "モデルの設計図どおりに、まだ無い表を作る", "表が無いと、保存も検索もできない"),
        (r"flash\(", "お知らせ(flash)", "次に表示する画面に出す、一言を用意する", "操作の結果を、利用者に伝える"),
        (r"login_user\(", "ログインする", "この利用者を、ログイン中にする", "次のリクエストからも、誰かが分かるようになる"),
        (r"logout_user\(", "ログアウトする", "ログイン中の状態を消す", "ログインが必要な画面を、使えなくする"),
        (r"\w+\.register_blueprint\(", "Blueprint の登録", "分けて作った URL のまとまりを、app に加える", "登録した URL が使えるようになる"),
        (r"[\w.]+\.init_app\(", "部品をアプリに結びつける", "先に作った部品を、app で使えるようにする", "作るのと、アプリに結びつけるのを、分けて書く形"),
        (r"[\w.]+\(", "関数・メソッドの呼び出し", f"{t.split('(')[0]} を実行する", "決まった処理を、ここで動かす"),
        (r"[\w.\[\]'\"]+\s*(\+|-|\*|/)=", "足し引きして入れ直す", "今の値を計算して、同じ場所に入れ直す", "数を増やしたり、減らしたりする"),
        (r"pass\b", "何もしない(pass)", "中身が無いことを示す", "空のままだと文法エラーになる場所に、置いておく"),
        (r"[\w.\[\]'\"]+\s*=", "値の書き換え(代入)", "左の場所に、右の値を入れる", "設定や、データの内容を変える"),
        (r"(\"\"\"|''')", "説明の文字列", "説明を書く", "動きには影響しない"),
        (r"[\)\]\}]", "閉じかっこ", "開いたかっこを閉じる", "ここまでが1まとまりだと示す"),
    ]
    for pat, kind, what, role in rules:
        if re.match(pat, t):
            return kind, what, role
    return "コードの続き", "この行を書く", ""


TAG_NAMES = {
    "!doctype": "HTML の宣言", "html": "ページ全体", "head": "ページの情報を書く場所", "meta": "ページの情報", "title": "タブに出る題名",
    "link": "CSS などの読み込み", "body": "画面に出る部分", "div": "まとまりの箱", "p": "段落", "h1": "いちばん大きい見出し", "h2": "見出し", "h3": "小さい見出し",
    "a": "リンク", "ul": "箇条書き", "ol": "番号つきの箇条書き", "li": "箇条書きの1項目", "table": "表", "thead": "表の見出し部分", "tbody": "表の本体",
    "tr": "表の1行", "th": "表の見出しのマス", "td": "表のマス", "form": "入力フォーム", "input": "入力欄・ボタン", "label": "入力欄の名前",
    "button": "ボタン", "select": "選択欄", "option": "選択肢", "textarea": "複数行の入力欄", "span": "文の中のまとまり", "br": "改行", "hr": "区切り線",
    "nav": "メニュー", "header": "ページの上の部分", "footer": "ページの下の部分", "main": "ページの中心部分", "script": "JavaScript", "style": "見た目の指定",
    "img": "画像", "dl": "説明のリスト", "dt": "説明のリストの見出し", "dd": "説明のリストの中身", "strong": "強調",
}


def _html_kind(text):
    t = text.strip()
    jin = [
        (r"\{%-?\s*extends\s+['\"]([^'\"]+)", "土台を引き継ぐ(extends)", lambda m: f"{m.group(1)} を土台にする", "共通の部分は土台に任せて、違う所だけを書く"),
        (r"\{%-?\s*block\s+(\w+)", "ブロックの始まり(block)", lambda m: f"「{m.group(1)}」の中身を書き始める", "土台の同じ名前の場所に、ここの中身が入る"),
        (r"\{%-?\s*endblock", "ブロックの終わり", lambda m: "ブロックを閉じる", "ここまでが、ブロックの中身"),
        (r"\{%-?\s*from\s+['\"]([^'\"]+)['\"]\s+import\s+([\w, ]+)", "部品の読み込み(from import)", lambda m: f"{m.group(1)} から {m.group(2).strip()} を読み込む", "別のファイルの部品(マクロ)を、使えるようにする"),
        (r"\{%-?\s*include\s+['\"]([^'\"]+)", "部品を差し込む(include)", lambda m: f"{m.group(1)} を、この場所に入れる", "同じ部分を、複数の画面で使い回す"),
        (r"\{%-?\s*macro\s+(\w+)", "部品の定義(macro)", lambda m: f"{m.group(1)} という名前の「HTMLの部品(マクロ)」を作り始める", "同じHTMLを何度も書かずに、名前で呼び出して使い回せるようにする"),
        (r"\{%-?\s*for\s+(.+?)\s*-?%\}", "くり返し(for)", lambda m: f"for {m.group(1)}", "データの数だけ、中のHTMLを出す"),
        (r"\{%-?\s*if\s+(.+?)\s*-?%\}", "条件分岐(if)", lambda m: f"{m.group(1)} のときだけ出す", "場合によって、表示を変える"),
        (r"\{%-?\s*(elif|else)", "条件分岐の続き", lambda m: "そうでない場合を書き始める", "条件に合わないときの表示"),
        (r"\{%-?\s*end(\w+)", "終わりの印", lambda m: f"{m.group(1)} を閉じる", "ここまでが中身。書き忘れると、テンプレートのエラーになる"),
        (r"\{%-?\s*with\s", "with", lambda m: "この中だけで使う値を用意する", "中で、その名前を使えるようにする"),
        (r"\{%-?\s*set\s+(\w+)", "値を入れる(set)", lambda m: f"{m.group(1)} に値を入れる", "あとで使う値に、名前を付ける"),
        (r"\{\{\s*[\w.]*hidden_tag\(\)", "CSRF対策の欄", lambda m: "見えない入力欄(鍵)を出す", "フォームを送るときに、正しい画面から来たことを確かめる"),
        (r"\{\{\s*render_field\(([^)]*)\)", "入力欄を出す", lambda m: f"{m.group(1)} の欄を出す", "ラベル・入力欄・エラー文を、まとめて表示する"),
        (r"\{\{\s*(.+?)\s*\}\}", "値の表示 {{ }}", lambda m: f"{m.group(1)} を画面に出す", "Python から渡った値を、画面に表示する"),
    ]
    for pat, kind, what, role in jin:
        m = re.match(pat, t)
        if m:
            return kind, what(m), role
    m = re.match(r"</\s*([\w-]+)", t)
    if m:
        name = m.group(1).lower()
        return "閉じタグ", f"<{name}> を閉じる", f"{TAG_NAMES.get(name, name)}が、ここで終わると示す"
    m = re.match(r"<\s*(!?[\w-]+)", t)
    if m:
        name = m.group(1).lower()
        label = TAG_NAMES.get(name, name)
        role = {"form": "ここで入力した内容を、サーバーへ送る", "a": "押すと、href の URL へ移る"}.get(name, f"{label}を作る")
        return f"HTMLのタグ <{name}>", f"{label}を書く", role
    if "{{" in t:
        return "文字と値の表示", "文字と、{{ }} の値を出す", "画面に表示する内容"
    return "画面に出る文字", "文字を書く", "そのまま画面に表示される"


def _css_kind(text):
    t = text.strip()
    if t.endswith("{"):
        return "見た目を付ける相手(セレクタ)", f"「{t[:-1].strip()}」の見た目を書き始める", "どの部分の見た目を変えるかを指定する"
    if t.startswith("}"):
        return "閉じかっこ", "見た目の指定を閉じる", "ここまでが、この相手への指定"
    m = re.match(r"([\w-]+)\s*:\s*([^;]*)", t)
    if m:
        return "見た目の指定", f"{m.group(1)} を {m.group(2).strip()} にする", "色・大きさ・余白などを決める"
    return "CSS の1行", "この行を書く", ""


def _kind(path, text, stack):
    if path.endswith(".py"):
        return _py_kind(text, stack, path)
    if path.endswith(".html"):
        return _html_kind(text)
    if path.endswith(".css"):
        return _css_kind(text)
    return "1行", "この行を書く", ""


# ---------------------------------------------------------------- どこの中か
VOID = {"meta", "link", "input", "br", "hr", "img", "!doctype", "source", "area", "base", "col", "wbr"}
HTML_STEP = re.compile(r"\{%-?\s*(block|for|if|macro|with|end\w+)\b\s*([^%]*?)-?%\}|<(/?)([A-Za-z][\w-]*)([^<>]*?)(/?)>")


def _push_html(stack, text):
    for m in HTML_STEP.finditer(text):
        word, arg, close, tag, _, selfclose = m.groups()
        if word:
            if word.startswith("end"):
                _pop(stack, "{% " + word[3:])
            else:
                stack.append(("{% " + word + " " + arg.strip()).strip() + " %}")
        elif close:
            _pop(stack, "<" + tag.lower() + ">")
        elif tag.lower() not in VOID and not selfclose:
            stack.append("<" + tag.lower() + ">")


def _pop(stack, head):
    for i in range(len(stack) - 1, -1, -1):
        if stack[i].startswith(head):
            del stack[i:]
            return


# ---------------------------------------------------------------- 解説(コメント)を読み分ける
TAG = re.compile(r"【([^】]{1,24})】")


def _tidy(s):
    rows = [r.rstrip() for r in s.strip("\n :：").split("\n")]
    while rows and not rows[-1].strip(" ⓵⓶⓷⓸⓹⓺⓻⓼⓽⓾"):
        rows.pop()
    if not rows:
        return ""
    rest = [len(r) - len(r.lstrip()) for r in rows[1:] if r.strip()]
    cut = min(rest) if rest else 0
    return "\n".join([rows[0].strip()] + [r[cut:] for r in rows[1:]])


def parse_note(note):
    """コメントから、役割・なぜ・無いと などを取り出す。印(【】)が無ければ、空"""
    out = {}
    parts = TAG.split(note or "")
    for tag, body in zip(parts[1::2], parts[2::2]):
        key = ("role" if tag in ("役割", "一言でいうと") else "why" if tag.startswith("なぜ") else "without" if tag == "無いと"
               else "args" if tag == "引数" else "returns" if tag == "戻り値" else None)
        if key and key not in out:
            body = _tidy(re.split(r"\n\s*■", body)[0])
            if body:
                out[key] = body
    return out


# ---------------------------------------------------------------- 正解のコード → かたまり
def build_units(path, src, before_src, final_src):
    lines, notes = lines_of(path, src)
    want = [norm(path, t) for _, t in lines]
    # 解説は、完成形のコメントのほうがくわしければ、同じ位置の行から借りる
    if final_src is not None and final_src != src:
        f_lines, f_notes = lines_of(path, final_src)
        sm = SequenceMatcher(None, want, [norm(path, t) for _, t in f_lines], autojunk=False)
        for tag, i1, i2, j1, _ in sm.get_opcodes():
            if tag != "equal":
                continue
            for i in range(i1, i2):
                other = f_notes.get(f_lines[j1 + i - i1][0], "")
                if len(other) > len(notes.get(lines[i][0], "")):
                    notes[lines[i][0]] = other
    # このステップで新しく書く行
    new = set(range(len(want)))
    if before_src is not None:
        b_lines, _ = lines_of(path, before_src)
        sm = SequenceMatcher(None, [norm(path, t) for _, t in b_lines], want, autojunk=False)
        for tag, _, _, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                new -= set(range(j1, j2))
    source = src.replace("\r\n", "\n").split("\n")
    units, stack, py_stack, group = [], [], [], None
    for idx in _split(path, lines, source):
        first_n, first = lines[idx[0]]
        text = " ".join(shown(path, lines[i][1]).strip() for i in idx)
        if path.endswith(".py"):
            ind = indent_of(first)
            while py_stack and py_stack[-1][0] >= ind:
                py_stack.pop()
            where = [h for _, h in py_stack]
        else:
            ind = indent_of(first)
            probe = list(stack)
            if re.match(r"\s*(</|\{%-?\s*end)", first):        # 閉じる行は、閉じる対象の外側にあるとみなす
                _push_html(probe, text)
            where = list(probe)
        kind, what, role = _kind(path, text, where)
        note = "\n".join(dict.fromkeys(notes[lines[i][0]] for i in idx if notes.get(lines[i][0])))
        # 解説の無い行は、空行をはさまずに続いている、上の解説を「かたまりの解説」として見せる
        if group and any(not source[n - 1].strip() for n in range(group[1] + 1, first_n) if n - 1 < len(source)):
            group = None
        shared = "" if note else (group[0] if group else "")
        last_n = lines[idx[-1]][0]
        group = (note, last_n) if note else ((group[0], last_n) if group else None)
        units.append({"idx": idx, "line": first_n, "code": [shown(path, lines[i][1]) for i in idx], "kind": kind, "what": what,
                      "generic": role, "note": note, "shared": shared, "parsed": parse_note(note), "indent": ind,
                      "where": [w[:60] for w in where], "isNew": any(i in new for i in idx),
                      "after": shown(path, lines[idx[0] - 1][1]).strip() if idx[0] else "",
                      "before": shown(path, lines[idx[-1] + 1][1]).strip() if idx[-1] + 1 < len(lines) else ""})
        if path.endswith(".py"):
            if re.match(r"\s*(class|def|async def|if|elif|else|for|while|with|try|except|finally)\b", first) and text.rstrip().endswith(":"):
                py_stack.append((ind, text.rstrip(": ")))
        elif path.endswith(".html"):
            _push_html(stack, text)
    return {"lines": lines, "want": want, "units": units}


# ---------------------------------------------------------------- 自分のコードと比べる
def compare(path, exp, mine_src, before_src):
    """かたまりごとの状態を返す。
    done=書けた / indent=字下げが違う / moved=別の場所にある / fix=直す / partial=書きかけ / todo=まだ"""
    got_lines = lines_of(path, mine_src)[0] if mine_src is not None else []
    got = [norm(path, t) for _, t in got_lines]
    want = exp["want"]
    match, gap = {}, {}
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, got, want, autojunk=False).get_opcodes():
        for j in range(j1, j2):
            if tag == "equal":
                match[j] = i1 + j - j1
            else:
                gap[j] = range(i1, i2)
    used = set(match.values())
    old = {norm(path, t) for _, t in lines_of(path, before_src)[0]} if before_src is not None else set()
    units = []
    for u in exp["units"]:
        miss = [j for j in u["idx"] if j not in match]
        state, hint = "done", None
        if not miss:
            i = match[u["idx"][0]]
            have = indent_of(got_lines[i][1])
            if path.endswith(".py") and have != u["indent"]:
                state, hint = "indent", {"line": got_lines[i][0], "mine": got_lines[i][1].rstrip(), "have": have, "need": u["indent"]}
        else:
            j = miss[0]
            moved = [next((i for i, g in enumerate(got) if i not in used and g == want[k]), None) for k in miss]
            if all(m is not None for m in moved) and sum(len(want[k]) for k in miss) >= 8:
                used.update(moved)
                state, hint = "moved", {"line": got_lines[moved[0]][0], "mine": got_lines[moved[0]][1].rstrip(), "want": shown(path, exp["lines"][j][1])}
            else:
                best = None
                for i in gap.get(j, ()):
                    if i in used:
                        continue
                    ratio = SequenceMatcher(None, got[i], want[j], autojunk=False).ratio()
                    starts = len(got[i]) >= 2 and want[j].startswith(got[i])
                    if (starts or ratio >= 0.6) and (best is None or (starts, ratio) > best[:2]):
                        best = (starts, ratio, i)
                if best:
                    starts, _, i = best
                    used.add(i)
                    state = "fix" if (got[i] in old or not starts) else "partial"
                    hint = {"line": got_lines[i][0], "mine": got_lines[i][1].rstrip(), "want": shown(path, exp["lines"][j][1]), "old": got[i] in old}
                elif len(miss) < len(u["idx"]):
                    state = "partial"
                    hint = {"line": None, "mine": "", "want": shown(path, exp["lines"][j][1])}
                else:
                    state = "todo"
        # 「どこに書くか」を、自分のファイルの行番号で示す(直前に書けた行の下)
        prev = [match[j] for j in range(u["idx"][0]) if j in match]
        at = got_lines[prev[-1]][0] if prev else None
        units.append({"state": state, "hint": hint, "myLine": got_lines[match[u["idx"][0]]][0] if u["idx"][0] in match else None, "afterLine": at})
    extra = [{"line": got_lines[i][0], "text": got_lines[i][1].rstrip(), "old": got[i] in old} for i in range(len(got)) if i not in used]
    syntax = None
    if path.endswith(".py") and mine_src and mine_src.strip():
        try:
            ast.parse(mine_src)
        except SyntaxError as e:
            syntax = {"line": e.lineno, "msg": e.msg}
        except ValueError:
            pass
    return units, extra, syntax
