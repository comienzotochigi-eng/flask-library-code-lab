# Code Lab:図書館アプリを、書きながら理解する学習支援アプリ

Flask で「図書館貸出管理アプリ」を自分の手で作るための、ローカルで動く学習支援アプリです。
コードを読むだけでなく、**次に何を書くか・その行の役割は何か**を見ながら VSCode で打ち込みながら確かめて進められます。

作る図書館アプリは、**CSS を使わない版**(HTML と Python だけ)です。見た目の調整を省き、Flask の仕組みについて、
より深く理解できる内容になっています。

## 作ったきっかけ

Flask を学んでいて、次のことに困りました。

| 困りごと | このアプリでの解決 |
|---|---|
| ファイルどうしが、どこでつながっているか分からない | 連携図を自動で作る |
| そのコードを、なぜ書くのか分からない | 行ごとの役割と解説を出す。コードを1か所壊して動かす |
| 何をすると、どうなるのかイメージできない | 結果を予測してから操作し、実行された行と SQL を見る |
| 追加や修正をするうちに、何をしているか分からなくなる | 6つのステップに分け、差分を表示する |
| 次に何を書けばよいか分からない | 「書くサポート」が、次の1行を案内する |

## 画面

### 全体像(ファイルの連携図)

![ファイルの連携図](docs/map.png)

### 作る順番

![作る順番の画面](docs/steps.png)

### 書くサポート(VSCode の横に置いて使う)

保存するたびに自分のコードを調べて、次の行へ進みます。打ち間違いは、違う所を黄色で示します。

<img src="docs/nav.png" alt="書くサポートの画面" width="420">

## 起動の方法

Python 3 が必要です。

**Windows なら、`start.bat` をダブルクリック**するだけです。最初の1回は、専用の環境(`.venv`)を作って部品を入れるので、数分かかります。
2回目からは、すぐ起動します。ブラウザで http://127.0.0.1:5050 を開きます。

手で行うときは、このフォルダで、順に実行します。

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements.txt
```

```powershell
python lab.py
```

ブラウザで http://127.0.0.1:5050 を開きます。練習用の管理者は `demo` / `demo1!` です。
(アプリは、自分のパソコンの中だけで使う想定です。インターネットに公開しないでください。)

## 学習の進め方

1. **全体像**:完成するアプリと、ファイルのつながりを見る
2. **作る順番**:ステップを選んで、何を足すのか、なぜ足すのかを読む
3. **自分で書いて進める(VSCode)** → **書くサポートを開く**:案内を見ながら打ち込んで保存する
4. **動かして見る**:結果を予測してから操作する
5. **壊してみる**:コードを1か所変えて、その行が必要な理由を確かめる

自分で書いたコードは `workspace/` に保存されます。途中のステップから始めるときは「ここまでのコードを用意する」を押します。

---

## 図書館アプリの作り方(CSS 無し版)

### 作るもの

図書館の職員(管理者)がログインして、本と利用者を登録し、貸出と返却を管理するアプリです。

| 機能 | 内容 |
|---|---|
| 管理者 | 登録、ログイン、ログアウト |
| 本 | 一覧、登録、編集、削除。同じ題名と著者の本は登録できない |
| 利用者 | 一覧、登録、編集、削除。同じメールアドレスは登録できない |
| 貸出・返却 | 貸出で在庫が1減り、返却で1戻る。在庫0の本は貸せない |
| 保護 | ログインしていない人は、ログイン画面へ移動する |

使う部品:Flask、Blueprint、Flask-SQLAlchemy、Flask-Migrate、Flask-WTF(WTForms)、Flask-Login、Jinja2

### データの形

| テーブル | クラス | 主な列 |
|---|---|---|
| admin | `Admin` | id、adminname、password(ハッシュ値) |
| users | `User` | user_id、name、email |
| books | `Books` | book_id、title、author、genre、stock |
| borrows | `Borrows` | borrows_id、user_id、book_id、borrowed_date、returned_date |

### フォルダの形(完成)

```
library-app/
  app.py            入口。全部をつなぐ
  config.py         設定
  models.py         テーブル
  application/
    admin/          forms.py、views.py
    books/          forms.py、views.py
    users/          forms.py、views.py
    borrow/         forms.py、views.py
  templates/        画面(HTML)
```

### ステップ1:データの形と設定(models.py、config.py)

アプリは、扱うデータが決まらないと作れないので、最初に書きます。

```python
class Borrows(db.Model):
    __tablename__ = 'borrows'
    borrows_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))
    book_id = db.Column(db.Integer, db.ForeignKey('books.book_id'))
    borrowed_date = db.Column(db.DateTime)
    returned_date = db.Column(db.DateTime)
    user = db.relationship('User')
    book = db.relationship('Books')
```

- `ForeignKey`:別のテーブルの番号を指します。「だれが」「どの本を」借りたかを表します。
- `relationship`:`borrow.user.name` のように、借りた人の名前をそのまま取り出せます。
- この時点では入口(app.py)が無いので、起動できません。

### ステップ2:管理者のログインと登録(application/admin/)

`forms.py`(入力チェック)→ `views.py`(URL ごとの処理)→ HTML の順に書きます。

```python
if form.validate_on_submit():
    name = form.username.data
    password = form.password.data
    user = Admin.query.filter_by(adminname=name).first()
    if user is not None and user.check_password(password):
        login_user(user)
        return redirect(url_for("admin.top"))
    flash("認証不備です")
```

- フォームに入力されたユーザー名を、データベースの `adminname` と照合します。
- パスワードはそのまま保存せず、ハッシュ値(元に戻せない文字列)にします。

### ステップ3:app.py で全部をつなぐ

ここで初めて起動して、ログインできるようになります。

```python
app = Flask(__name__)
app.config.from_object("config.Config")
db.init_app(app)
with app.app_context():
    db.create_all()
app.register_blueprint(admin_bp)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "admin.login"
```

- `register_blueprint`:分けて作った URL のまとまりを、アプリに加えます。
- `login_view`:ログインしていない人の移動先です。

### ステップ4:本の管理(application/books/)

本の一覧、登録、編集、削除を作り、`app.py` に `books_bp` を登録します。貸出の前に、貸す本のデータが必要です。

- 在庫は `InputRequired` と `NumberRange(min=0)` で確かめます。
- 同じ題名と著者の本は、`forms.py` の `validate_author` で止めます。編集中の本は、比べる相手から除きます。
- 貸出中の本は削除できません。

### ステップ5:利用者の管理(application/users/)

利用者の一覧、登録、編集、削除を作ります。貸出には、借りる人のデータが必要です。

- フォームに入力されたメールアドレスを、`users` テーブルの `email` と照合し、すでにあればエラーにします。
- 本を借りている利用者は削除できません。

### ステップ6:貸出と返却(application/borrow/)

このアプリの中心の処理です。

```python
db.session.add(newborrow)              # 貸出の記録を1行足す
book = Books.query.get(form.book_id.data)
book.stock -= 1                        # 在庫を1つ減らす
db.session.commit()                    # 2つの変更を、まとめて確定する
```

- 貸出中とは、返却日(`returned_date`)がまだ空の行のことです。
- 返却では、まだ返していないときだけ在庫を戻します。2回押しても、在庫は増えすぎません。

---

## 学習支援アプリの仕組み

AI の API は使わず、教材のコードを決まった手順で解析します。

| ファイル | 役割 |
|---|---|
| `lab.py` | 画面と API(Flask)。練習用アプリの起動と停止 |
| `analyzer.py` | ソースを解析して、連携図・URL の一覧・コメントの解説を作る |
| `steps.py` | ステップごとのコードと、差分を作る |
| `navi.py` | 自分のコードと正解を比べて、次に書く行を決める |
| `html_help.py` | HTML の行の、初心者向けの解説を作る |
| `runner.py` | アプリのコピーを起動して、実行された行・SQL・応答を記録する |
| `probe.py` | 各ステップを実際に起動して、動くか調べる |
| `static/` | 画面(HTML、CSS、JavaScript。外部ライブラリなし) |
| `lessons/library_app/` | 教材データ(ステップ、予測クイズ、壊す課題) |
| `library-app/` | 完成した図書館アプリ(解説コメント付き) |

練習はコピー(`.sandbox/`)の中で動くので、元のコードとデータベースは変わりません。

## テスト

```powershell
python tests/check_work.py
```

`check_library.py` は、`python lab.py` を起動したまま、別の画面で実行します。クイズの答えと、壊す課題の結果が、実際の動きと合うかを確かめます。

```powershell
python tests/check_library.py
```

## 生成 AI の利用

このアプリと、`library-app/` のコードと解説コメントは、生成 AI(Claude Code)を使って作成しました。
困りごとの整理、必要な機能の指定、実際に触っての確認と改善の指示は、私が行っています。
