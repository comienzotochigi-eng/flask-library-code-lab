# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆config.py:設定ファイル◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# アプリの設定を1か所にまとめるファイル。
# app.py の app.config.from_object("config.Config") で、
# このクラスに書いた「大文字の名前」の設定が、まとめて読み込まれる。
#
# 【各設定の役割】
#   DEBUG                          :開発中のモード
#   SECRET_KEY                     :署名に使う秘密の文字列
#   SQLALCHEMY_TRACK_MODIFICATIONS :モデルの変更を追跡する機能(使わないので False)
#   SQLALCHEMY_DATABASE_URI        :どのDBを使うか
#
# 実行の流れ(設定が使われるまで)
#   ① app.py の app = Flask(__name__)             ← app.config には、Flask の初期値が入っている
#   ② app.config.from_object("config.Config")     ← 下の4つが app.config に入る
#        app.config["SECRET_KEY"] に 'secret-key' が入る
#   ③ db.init_app(app)                            ← app.config の SQLALCHEMY_DATABASE_URI を読む


# Config 【クラス】
#   【役割】設定を、クラスの変数としてまとめて持つ
class Config(object):

    # DEBUG 【設定】デバッグモード
    #   【役割】True にすると、
    #     ・コードを書き換えると、自動で再起動される
    #     ・エラーが起きたとき、詳しい内容がブラウザに表示される
    #   ※練習用の設定。公開するアプリでは False にする
    DEBUG = True

    # SECRET_KEY 【設定】署名に使う秘密の文字列
    #   使われる場所:① flash(お知らせ)の保存 ② ログイン状態の保存(セッション)
    #               ③ フォームの CSRF 対策(他のサイトからの勝手な送信を防ぐ合言葉)
    #   なぜ必要? → ブラウザに預ける情報を、書き換えられないように署名するため
    #   ※学習用の値。公開するアプリでは、推測されにくい長い文字列にする
    SECRET_KEY = "secret-key"

    # SQLALCHEMY_TRACK_MODIFICATIONS 【設定】SQLAlchemy の変更追跡
    #   【役割】モデルの変更を追跡するかどうか。使わないので False にして、余計な処理を増やさない
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # SQLALCHEMY_DATABASE_URI 【設定】使うデータベースの接続先
    #   URI は「接続先の住所」。「DBの種類:///場所」の形で書く
    #     sqlite     :別のサーバーを用意しなくても使える、ファイル1つのDB
    #     librarydb.sqlite :データを保存するファイルの名前
    #   このように相対パスで書くと、Flask-SQLAlchemy は instance フォルダの中にファイルを作る
    #     (app.py があるフォルダで起動すると library_app_最終版/instance/librarydb.sqlite)
    SQLALCHEMY_DATABASE_URI = "sqlite:///librarydb.sqlite"
