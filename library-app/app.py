# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆app.py:アプリの本体(起動の入口)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# アプリ起動用ファイル。
# 図書館の「本」と「利用者」を登録し、本の貸出・返却を管理するWebアプリ。
# 管理者(図書館の職員)がログインして使う。
#
# 起動の方法(このファイルがあるフォルダで実行する)
#   pip install -r requirements.txt   ← 最初の1回だけ
#   python app.py
#   ブラウザで http://127.0.0.1:5000/ を開く
#
# 実行の流れ(python app.py を実行したとき。上の行から順に動く)
#   ① import                       ← models.py と、4つの views.py(と forms.py)が読み込まれる
#   ② app = Flask(__name__)        ← app にアプリ本体が入る
#   ③ app.config.from_object(...)  ← config.py の設定が入る
#   ④ db.init_app(app)             ← db とアプリが結びつく
#   ⑤ db.create_all()              ← 無いテーブルが作られる
#   ⑥ register_blueprint × 4       ← URL が登録される
#   ⑦ LoginManager の設定          ← ログイン管理が働く
#   ⑧ app.run()                    ← サーバーが起動して、アクセスを待つ

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆flask の Flask、redirect、url_for◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#  Flask    【クラス】アプリ本体を作る。このファイルで、1回だけ使う
#     app = Flask(__name__)                          ← これで作った app に、設定・DB・URLを足していく
#  redirect 【関数】「別のURLへ移動して」という返事を作る。下の show_home() で使う
#  url_for  【関数】「Blueprint名.関数名」から URL を作る
#     return redirect(url_for('admin.login'))        ← 「/」を開いた人を、ログイン画面 /admin/ へ移動させる
from flask import Flask, redirect, url_for

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆Migrate 【クラス】◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】テーブルの作成・変更を、コマンド(flask db ...)で管理できるようにする
#     migrate = Migrate(app, db)      ← 下で1回だけ使う
from flask_migrate import Migrate

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆db、Admin:models.py から読み込む◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#  db 【SQLAlchemyのオブジェクト】DB操作の窓口(models.py で作ってある)
#     db.init_app(app)       ← db を、このアプリに結びつける
#     db.create_all()        ← テーブルが無ければ作る
#     Migrate(app, db)       ← Migrate に、対象のDBを教える
#  Admin 【クラス】管理者テーブルの設計図。下の load_user() で、ログイン中の管理者のデータを取り出すのに使う
#     return Admin.query.get(int(user_id))
from models import db, Admin

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆LoginManager 【クラス】アプリ全体のログインの管理役◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#     login_manager = LoginManager()                 ← 管理役を作る
#     login_manager.init_app(app)                    ← このアプリに結びつける
#     login_manager.login_view = "admin.login"       ← 未ログインの人の移動先を決める
#     @login_manager.user_loader                     ← ログイン中の人の探し方を登録する
from flask_login import LoginManager

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆Blueprintの読み込み◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】各 views.py で作った Blueprint(機能ごとのURLのまとまり)を読み込み、
#         下の app.register_blueprint(...) に渡して、アプリに登録する
#     読み込み元                      名前        登録されるURL
#     application/admin/views.py     admin_bp    /admin/...  (ログイン・ログアウト・管理者登録・ホーム)
#     application/books/views.py     books_bp    /books/...  (本の一覧・登録・編集・削除)
#     application/borrow/views.py    borrow_bp   /borrow/... (貸出中一覧・貸出・返却)
#     application/users/views.py     users_bp    /users/...  (利用者の一覧・登録・編集・削除)
from application.admin.views import admin_bp
from application.books.views import books_bp
from application.borrow.views import borrow_bp
from application.users.views import users_bp

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆アプリを作る◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】Flask(__name__) 【クラスの呼び出し】アプリ(app)を1つ作る
#   __name__:このファイルの名前。Flask が templates フォルダなどの場所を知るのに使う
app = Flask(__name__)

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆設定をまとめて読み込む◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】"config.Config" は「config.py の中の Config クラス」を、文字で指定している
#   Config クラスの「大文字の名前」(DEBUG、SECRET_KEY など)が、app.config に入る
app.config.from_object("config.Config")

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆DBの道具(db)を、このアプリに結びつける◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】models.py では、アプリを渡さずに db を作ったので、ここで後から結びつける。
#   結びつくと、app.config の SQLALCHEMY_DATABASE_URI を見て、DBに接続できるようになる。
db.init_app(app)

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆テーブルを作る◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#  db.create_all()  models.py の設計図(Admin、User、Books、Borrows)をもとに、テーブルを作る。
#                   すでにあるテーブルは、何もしない(データも消えない)
#  app.app_context() 「どのアプリのDBか」を Flask に伝える範囲
with app.app_context():
    db.create_all()

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆Migrate(app, db)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】flask db init / migrate / upgrade が使えるようになる
migrate = Migrate(app, db)

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆Blueprint の登録◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】app.register_blueprint(○○_bp) で、Blueprint のURLを、アプリに登録する
app.register_blueprint(admin_bp)
app.register_blueprint(books_bp)
app.register_blueprint(borrow_bp)
app.register_blueprint(users_bp)

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆ログイン管理(flask_login)の設定◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#  LoginManager()               ログインの管理役を作る。
#  login_manager.init_app(app)  この管理役を、アプリに結びつける
#  結びつけると、各 views.py の login_user、@login_required、current_user が働くようになる。
login_manager = LoginManager()
login_manager.init_app(app)

# ◆login_view の設定
# ログインしていない人が、@login_required の画面を開いたとき移動させる先。
# "admin.login" は「Blueprint admin の、関数 login」(=ログイン画面)
login_manager.login_view = "admin.login"

# ◆login_message の設定
# ログインしていない人が移動されたときに、画面に出すメッセージ(flash で出る)
login_manager.login_message = "認証していません：ログインしてください"

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆ログイン中の人を探す関数◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# @login_manager.user_loader 【デコレータ】下の関数を「ログイン中の人を探す関数」として登録する
# load_user(user_id) 【関数】
#   受け取るもの:user_id(文字列。例 '1')← flask_login が、ブラウザに記録されたIDを渡す
#   返すもの   :そのIDの Admin のオブジェクト(いなければ None)
#   Admin.query.get(int(user_id)):受け取ったIDを、データベース(adminテーブル)の id と照合して、その管理者を取り出す
#   int(user_id):'1' を 1 に変換する(DBの id 列は整数のため)
#   ブラウザに記録されるのは「管理者のID」だけなので、画面を開くたびに、そのIDで管理者を取り出し直して、current_user を作る
#
# 実行の流れ(taro = id 1 の管理者が、ログイン済みで /books/ を開く)
#   ① ブラウザが /books/ を要求         ← セッション(Cookie)に '_user_id': '1' が入っている
#   ② flask_login が load_user('1') を呼ぶ ← user_id に '1' が入る
#   ③ int('1')                          ← 1 になる
#   ④ Admin.query.get(1)                ← 1 を adminテーブルの id と照合する → taro の Admin
#   ⑤ return                            ← taro の Admin が返り、current_user に入る
#   ⑥ 画面の「ログイン中:taroさん」     ← current_user.adminname の値 'taro'
@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆自作フィルター(日時の表示の形を整える)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# @app.template_filter('format_datetime') 【デコレータ】
#   下の関数を、HTML で | の後ろに書けるフィルターとして登録する。かっこの中の文字が、フィルターの名前
# format_datetime(value) 【関数】
#   【役割】日時を「2026/11/27 19:49」の形の文字にする(そのまま表示すると、秒より細かい数字まで出る)
#   受け取るもの:value(| の左に書いた値。貸出日の datetime。空なら None)
#   返すもの   :画面に出す文字
#   strftime の記号:%Y 年、%m 月、%d 日、%H 時、%M 分
#   使う場所:templates/borrow/active.html の {{ borrow.borrowed_date|format_datetime }}
#
# 実行の流れ(貸出日が 2026-11-27 19:49:30 の貸出を表示する)
#   ① active.html の borrow.borrowed_date|format_datetime
#   ② format_datetime(貸出日)             ← value に datetime(2026, 11, 27, 19, 49, 30) が入る
#   ③ value is None                       ← False なので、次の行へ
#   ④ value.strftime("%Y/%m/%d %H:%M")    ← '2026/11/27 19:49'
#   ⑤ return                              ← この文字が、画面の <td> の中に出る
@app.template_filter('format_datetime')
def format_datetime(value):
    if value is None:
        return ""
    return value.strftime("%Y/%m/%d %H:%M")

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆「/」(一番上のURL)を開いたときの処理◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# @app.route('/') 【デコレータ】URL「/」と、下の関数を結びつける
# show_home() 【関数】
#   【役割】ログイン画面へ移動させる(「/」専用の画面は無く、最初はログイン画面を見せたいため)
#   url_for('admin.login'):Blueprint admin の関数 login のURLを作る → '/admin/'
#
# 実行の流れ
#   ① ブラウザで http://127.0.0.1:5000/ を開く  ← GET /
#   ② show_home() が実行される                  ← @app.route('/') に一致
#   ③ url_for('admin.login')                    ← '/admin/' が返る
#   ④ redirect('/admin/')                       ← 「/admin/ へ移動して」という返事(302)
#   ⑤ ブラウザが /admin/ を開く                 ← admin/views.py の login() が動く
@app.route('/')
def show_home():
    return redirect(url_for('admin.login'))

# ----------------------------------------
# ◆サーバーの起動◆
# ----------------------------------------
# if __name__ == '__main__': 「python app.py」で直接実行されたときだけ、サーバーを起動する
#   直接実行したとき __name__ には '__main__' が入る。他のファイルから読み込んだときは 'app' が入る
if __name__ == '__main__':
    app.run()
