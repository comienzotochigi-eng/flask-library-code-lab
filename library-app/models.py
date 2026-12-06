# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆models.py:テーブルの設計図◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ■データベースの表を定義するためのファイル■
# このアプリのテーブル
#   admin   管理者(ログインする人)
#   users   利用者(本を借りる人)
#   books   本
#   borrows 貸出の記録(誰が・どの本を・いつ借りて・いつ返したか)
#
# 連携先
#   app.py が db と Admin を使う。application/ の各 forms.py と views.py が、各クラスを使う。

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆flask_sqlalchemy の SQLAlchemy(クラス)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#   DBを、Pythonのクラスで操作するための道具(Flask用に作られたもの)
#   下の db = SQLAlchemy() で、道具箱の実物(db)を作る。
from flask_sqlalchemy import SQLAlchemy

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆werkzeug.security の generate_password_hash、check_password_hash(どちらも関数)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#   generate_password_hash(文字)         :パスワードを、元に戻せない文字列(ハッシュ値)に変える。set_password で使う。
#   check_password_hash(ハッシュ値, 文字):入力された文字が、そのハッシュ値と合っているか調べる(True / False)。check_password で使う。
from werkzeug.security import generate_password_hash, check_password_hash

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆flask_login の UserMixin(クラス)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】「ログイン管理(Flask-Login)が、ユーザーに求める機能」を、まとめて持っている、継承用のクラス
#   ■ Mixin(ミックスイン)とは
#     →単独で使うものではなく、「他のクラスに、機能を足すために、継承する」ためのクラス。
#       class Admin(UserMixin, db.Model) と書くと、Admin が、UserMixin の中身(下の4つ)を、そのまま使える。
#   ■ UserMixin が用意してくれる4つ(Admin の中に、自分で書かなくてよい)
#     is_authenticated  →「ログイン済みか」。Admin では、常に True。
#                         (ログインしていない人は、別の「匿名ユーザー」になり、そちらは False。
#                           current_user には、ログインの状況によって、Admin か匿名ユーザーのどちらかが入る)
#     is_active         →「有効なユーザーか」。常に True
#     is_anonymous      →「匿名(ログインしていない)ユーザーか」。常に False
#     get_id()          →ユーザーの id を、文字列にして返す(例:id が 1 なら、'1')
#   ■ 書き方
#     ・is_authenticated は、「プロパティ」。()を付けずに、user.is_authenticated と書く。
#       (HTML では、current_user.is_authenticated)
#     ・get_id() は、self だけを受け取る。「IDを受け取る」関数ではなく、「IDを返す」関数。
#       返す値は文字列なので、app.py の load_user(user_id) の user_id にも、文字列('1')が入る
#     ・get_id() は、Admin の「id」という名前の列を見て動く。このアプリの Admin は、主キーが id なので、そのまま動く。
#       (User は主キーが user_id。User もログインさせる場合は、get_id を自分で書いて置き換える必要がある)
#   ■ get_id() の中身(UserMixin の実際のコード)と、1行ずつの意味
#       def get_id(self):                    ← self は、呼ばれたユーザー本人。user.get_id() と呼ぶ
#           try:                             ← 「この中でエラーが起きるかも」の宣言
#               return str(self.id)          ← id 列の値を読み、文字列にして返す(1 → '1')
#           except AttributeError:           ← self.id が存在しないときのエラーだけ受け止める
#               raise NotImplementedError("No `id` attribute - override `get_id`") from None
#                                            ← 「id が無い。get_id を書き直して」という別のエラーにする
#   呼ぶ人:login_user(user) が内部で呼び、返った文字をセッション(Cookie)に預ける。自分では呼ばない
from flask_login import UserMixin

# ----------------------------------------
# ◆db(データベース操作の道具箱)◆
# ----------------------------------------
# 【役割】
#   db = SQLAlchemy() 【オブジェクトを作る】
#   アプリ(app)を渡さずに作る。app.py の db.init_app(app) で、あとから結びつける
#   → models.py が app.py を import しなくて済む(お互いを読み込み合う形を避けられる)
#   db が持つ主な道具
#     db.Model         テーブルの設計図の「親クラス」
#     db.Column        列を定義する
#     db.Integer / db.String / db.DateTime   列の型
#     db.ForeignKey    他のテーブルとつなぐ印
#     db.relationship  他のテーブルの行を、直接たどれるようにする
#     db.session       追加・削除・確定の窓口(add / delete / commit)
db = SQLAlchemy()


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆管理者テーブル(ログインする人)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# class Admin(UserMixin, db.Model) 【クラス】
#   db.Model を継承する → テーブルの設計図になる(クラス名 Admin ↔ テーブル admin)
#   UserMixin も継承する → ログイン管理に必要な機能が使える
class Admin(UserMixin, db.Model):

    # テーブルの名前を付ける。管理者なので admin
    __tablename__ = 'admin'

    # id 【列】管理者のID
    #   db.Integer         :整数
    #   primary_key=True   :主キー(1行を見分ける番号。同じ値は2つ作れない)
    #   autoincrement=True :行を追加するたび、自動で 1, 2, 3... と増える
    #   なぜ名前を「id」にするか → UserMixin の get_id() が、self.id を読むため
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # adminname 【列】管理者名(ログイン画面の「ユーザー名」)
    #   db.String      :文字列
    #   nullable=False :空(NULL)を許可しない = 必須項目
    adminname = db.Column(db.String, nullable=False)

    # password 【列】パスワード(ハッシュ値で保存する。元のパスワードはDBに残らない)
    #   db.String(255) :255文字までの文字列(今のハッシュ値は162文字あるので、余裕を持たせる)
    #   nullable=False :空(NULL)を許可しない = 必須項目
    password = db.Column(db.String(255), nullable=False)

    # set_password(self, password) 【メソッド】
    #   【役割】パスワードをハッシュ値にして、password 列に入れる
    #   受け取る:self(この管理者)、password(元のパスワード。例 'abc1!')
    #   返す    :何も返さない(self.password に入れるだけ)
    #   使われる場所:admin/views.py の register()
    #   generate_password_hash の中身:
    #       salt = gen_salt(salt_length)                              ← ランダムな文字列(salt)を作る
    #       h, actual_method = _hash_internal(method, salt, password) ← salt とパスワードから、ハッシュを計算する
    #       return f"{actual_method}${salt}${h}"                      ← 「方式$salt$ハッシュ」をつなげた文字列を返す
    #   → 同じパスワードでも、salt が毎回違うので、毎回違う値になる
    def set_password(self, password):
        self.password = generate_password_hash(password)

    # check_password(self, password) 【メソッド】
    #   【役割】入力されたパスワードが、保存された値と合うか調べる
    #   受け取る:self(この管理者)、password(入力されたパスワード)
    #   返す    :True(合う)/ False(違う)
    #   使われる場所:admin/views.py の login()
    #   check_password_hash の中身:
    #       method, salt, hashval = pwhash.split("$", 2)   ← 保存値を「方式」「salt」「ハッシュ」に分ける
    #                                                          (分けられなければ False を返す)
    #       return hmac.compare_digest(                    ← 2つが同じか比べる
    #           _hash_internal(method, salt, password)[0], hashval)
    #                                                      ← 入力されたパスワードを、同じ salt で計算し直して比べる
    #   → ハッシュ値から元のパスワードには戻せないので、「同じ計算をして比べる」
    #
    # 実行の流れ(taro、パスワード 'abc1!')
    #   【管理者登録】
    #   ① user = Admin(adminname='taro')      ← user.adminname に 'taro' が入る
    #   ② user.set_password('abc1!')          ← user.password に 'scrypt:32768:8:1$…'(162文字)が入る
    #   ③ db.session.add(user) → commit()     ← admin テーブルに、id=1、'taro' の行ができる
    #   【ログイン】
    #   ④ user = Admin.query.filter_by(adminname='taro').first()  ← user に id=1 の taro が入る
    #   ⑤ user.check_password('abc1!')        ← True(同じ salt で計算して、一致した)
    #   ⑥ user.check_password('zzz1!')        ← False(計算結果が違う)→「認証不備です」
    def check_password(self, password):
        return check_password_hash(self.password, password)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆利用者テーブル(本を借りる人)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# class User(db.Model) 【クラス】テーブル users の設計図
#   ログインはしないので、UserMixin は継承しない
class User(db.Model):

    # テーブルの名前を付ける。利用者なので users
    __tablename__ = 'users'

    # user_id 【列】利用者のID(主キー。自動で増える)
    user_id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # name 【列】利用者名(必須)。同じ名前の人は登録できる
    #   nullable=False :空(NULL)を許可しない
    name = db.Column(db.String, nullable=False)

    # email 【列】メールアドレス
    #   DBの列は空を許可する設定。画面からの登録では、users/forms.py が
    #   「必須・形式・重複」をチェックする
    email = db.Column(db.String)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆本テーブル◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# class Books(db.Model) 【クラス】テーブル books の設計図
class Books(db.Model):

    # テーブルの名前を付ける
    __tablename__ = 'books'

    # book_id 【列】本のID(主キー。自動で増える)
    book_id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # title 【列】タイトル(必須)
    title = db.Column(db.String, nullable=False)

    # author 【列】著者(必須)
    author = db.Column(db.String, nullable=False)

    # genre 【列】ジャンル(空でもよい)
    genre = db.Column(db.String)

    # stock 【列】在庫数(必須)
    #   貸出すると -1(borrow/views.py の new)、返却すると +1(return_book)
    #   0 のときは貸出できない(borrow/forms.py の validate_book_id)
    stock = db.Column(db.Integer, nullable=False)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆貸出テーブル(貸出の記録)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# class Borrows(db.Model) 【クラス】テーブル borrows の設計図
#   返却しても行は消さず、返却日を入れるので、貸出の記録が残る
class Borrows(db.Model):

    # テーブルの名前を付ける
    __tablename__ = 'borrows'

    # borrows_id 【列】貸出のID(主キー。自動で増える)
    borrows_id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    # user_id 【列】借りた利用者のID
    #   db.ForeignKey('users.user_id') 【外部キー】「users テーブルの user_id 列と、つながる」という印
    #     なぜ? → 利用者の名前などを重ねて保存せず、IDだけ持つ(名前は users を見れば分かる)
    #     注意:SQLite は、外部キーを守らせる機能が初期設定では切れている
    #          → そのため、貸出中の削除は books/views.py と users/views.py で止めている
    user_id = db.Column(db.Integer, db.ForeignKey('users.user_id'))

    # book_id 【列】借りた本のID(books テーブルの book_id と、つながる)
    book_id = db.Column(db.Integer, db.ForeignKey('books.book_id'))

    # borrowed_date 【列】貸出日
    #   db.DateTime:日付と時刻。Python の datetime のオブジェクトを、そのまま入れられる
    #   画面では、app.py の自作フィルター format_datetime で形を整えて表示する
    borrowed_date = db.Column(db.DateTime)

    # returned_date 【列】返却日(返却されるまでは、空=NULL=貸出中)
    returned_date = db.Column(db.DateTime)

    # user 【relationship】この貸出の「利用者」の行を、直接たどれるようにする
    #   'User' は、つなぎ先のクラス名。貸出の user_id(外部キー)を、users テーブルの user_id と照合して、利用者を取り出す
    #   テーブルの列は増えない(Python側だけの便利機能)
    #   使う場所:borrow/active.html の {{ borrow.user.name }}
    # book 【relationship】この貸出の「本」の行を、直接たどれるようにする
    #   使う場所:borrow/active.html の {{ borrow.book.title }}、borrow/views.py の borrow.book.stock += 1
    #
    # 実行の流れ(利用者 花子=id 1 が、本 1「買い物」を借りた貸出 id 1)
    #   ① borrow = Borrows.query.get(1)  ← borrow に borrows の id=1 の行が入る(user_id=1、book_id=1)
    #   ② borrow.user_id                 ← 1(列の値)
    #   ③ borrow.user                    ← user_id の 1 が、users テーブルの user_id と自動で照合されて、花子が取り出される
    #   ④ borrow.user.name               ← '花子'
    #   ⑤ borrow.book.title              ← book_id の 1 を books テーブルの book_id と照合する → '買い物'
    user = db.relationship('User')
    book = db.relationship('Books')
