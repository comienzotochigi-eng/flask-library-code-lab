# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆admin/views.py:管理者のビュー(ホーム・ログイン・ログアウト・管理者登録)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 「どのURLを開いたら、何をするか」を書くファイル。
#
#   URL                 関数       すること        使う画面
#   /admin/top          top        ホーム          top.html
#   /admin/             login      ログイン        home.html
#   /admin/logout       logout     ログアウト      (画面なし。ログイン画面へ移動)
#   /admin/register     register   管理者登録      admin/adminregister_form.html

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆flask の道具箱◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# Blueprint       :URLを機能ごとに分けて管理する仕組み。下の admin_bp を作る
# render_template :templates/ のHTMLに値を渡して完成させ、画面として返す
# redirect        :「別のURLへ移動して」という返事(302)を作る
# url_for         :「Blueprint名.関数名」から、URLの文字列を作る
# flash           :次に開く画面に、1回だけ出すお知らせを預ける(SECRET_KEY を使う)
from flask import Blueprint, render_template, redirect, url_for, flash

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆db、Admin:models.py から読み込む◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# db    【SQLAlchemyのオブジェクト】追加と確定に使う
#     db.session.add(user) → db.session.commit()              ← register()
# Admin 【クラス】管理者テーブルの設計図。検索と、新しい管理者の作成に使う
#     user = Admin.query.filter_by(adminname=name).first()    ← login():入力された名前を adminname と照合する
#     user = Admin(adminname=name)                            ← register():新しい管理者を作る
from models import db, Admin

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆LoginForm、SignUpForm:同じフォルダの forms.py から読み込む◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# LoginForm  【クラス】ログイン画面の「入力欄」と「入力チェック」。login() で使う
#     form = LoginForm()                 ← フォームを作る
#     if form.validate_on_submit():      ← 送信されて、チェックに全部通ったら True
#     name = form.username.data          ← 入力されたユーザー名を取り出す
# SignUpForm 【クラス】管理者登録画面のフォーム。LoginForm に「同じユーザー名がないか」のチェックを足したもの
#     form = SignUpForm()                ← register()
from application.admin.forms import LoginForm, SignUpForm

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆flask_login(ログイン管理)の道具箱◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# login_user    :ログイン状態にする。中身(主な行)
#     if not force and not user.is_active: return False   ← UserMixin の is_active が True なら進む
#     user_id = getattr(user, ...id_attribute)()          ← user.get_id() を呼ぶ → user_id に '1' が入る
#     session["_user_id"] = user_id                       ← セッション(Cookie)に '1' を記録する
#     session["_fresh"] = fresh                           ← 「今ログインしたばかり」の印(True)
#     session["_id"] = ...                                ← ブラウザの識別用の文字列
# logout_user   :ログアウト状態にする
#     session から "_user_id"、"_fresh"、"_id" を取り除く(pop)
# login_required:付けた画面を、ログイン中の人だけが開けるようにする
#     elif not current_user.is_authenticated:
#         return current_app.login_manager.unauthorized() ← 未ログインなら login_view(admin.login)へ移動
# current_user  :いまログインしている人(Admin のオブジェクト)
#     ログインしていないときは「匿名ユーザー」で、is_authenticated が False になる
from flask_login import login_user, logout_user, login_required, current_user

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆Blueprint を作る◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】機能(管理者・本・利用者・貸出)ごとにファイルを分けて、読みやすくする
#   'admin'              :この Blueprint の名前。url_for('admin.login') の「admin」の部分になる
#   __name__             :このファイルの場所を、Flask に伝える
#   url_prefix='/admin'  :この Blueprint の全URLの先頭に「/admin」が付く
#   作ったオブジェクト → 変数 admin_bp に入る(app.py が import して登録する)
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆ホーム画面◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# @admin_bp.route("/top") /admin/top を開いたら、下の関数 top() を実行する
# @login_required         ログインしていない人は、ログイン画面へ移動させる
# top() 受け取る:なし / 返す:ホーム画面のHTML
#
# 実行の流れ
#   ログイン済みの taro が /admin/top を開く
#     ① login_required が current_user.is_authenticated を確認 ← True
#     ② top() が実行される
#     ③ render_template("top.html")   ← 画面が返る
#   ログインしていない人が開く
#     ① current_user.is_authenticated ← False
#     ② top() は実行されない
#     ③ ログイン画面(/admin/)へ移動
@admin_bp.route("/top")
@login_required
def top():
    return render_template("top.html")


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆ログイン◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# methods=["GET", "POST"] このURLが受け付ける、アクセスの種類
#   GET :ページを開く(画面を表示する)
#   POST:フォームの「ログイン」ボタンを押す(入力内容を送る)
#
# 実行の流れ(taro / abc1! でログイン成功)
#   ① POST /admin/                       ← username に 'taro'、password に 'abc1!' が送られる
#   ② current_user.is_authenticated      ← False
#   ③ form = LoginForm()                 ← form.username.data に 'taro' が入る
#   ④ form.validate_on_submit()          ← True
#   ⑤ name に 'taro'、password に 'abc1!' が入る
#   ⑥ user = ...filter_by(adminname='taro').first()  ← 'taro' を adminname と照合する → user に id 1 の Admin が入る
#   ⑦ user.check_password('abc1!')       ← True
#   ⑧ login_user(user)                   ← セッションに '_user_id': '1' が入る
#   ⑨ redirect('/admin/top')             ← ホーム画面へ
# 実行の流れ(パスワードが違う 'zzz1!')
#   ⑦ user.check_password('zzz1!')       ← False
#   ⑧ flash("認証不備です")
#   ⑨ render_template("home.html")       ← ログイン画面を、お知らせ付きで出し直す
@admin_bp.route("/", methods=["GET", "POST"])
def login():
    # current_user.is_authenticated:すでにログイン中か。ログイン中の人には、ログイン画面を出さない
    if current_user.is_authenticated:
        return redirect(url_for("admin.top"))

    # LoginForm():フォームのオブジェクトを作る
    #   POST のときは、送られた内容が username 欄、password 欄に自動で入る
    #   GET のときは、空のフォームになる(username.data は None)
    form = LoginForm()

    # form.validate_on_submit():送信されたときだけ入力チェックをして、結果を返す
    #   中身:return self.is_submitted() and self.validate()
    #     is_submitted():POST などの送信なら True。GET なら False
    #     validate()    :validators と validate_○○ を実行する。1つでもエラーなら False
    if form.validate_on_submit():
        # form.username.data:username 欄に入力された文字(例 'taro')
        name = form.username.data
        password = form.password.data

        # フォームのusernameに入力された内容(name)を、データベース(adminテーブル)のadminnameと照合する
        #   Admin.query               :admin テーブルを検索する入口
        #   .filter_by(adminname=name):「adminname が name と同じ」という検索条件を指定する(ここでは、まだ検索しない)
        #   .first()                  :検索を実行して、最初の1件を取り出す。無ければ None
        user = Admin.query.filter_by(adminname=name).first()

        # user is not None :その名前の管理者がいたか
        # and              :左が False なら右は実行しない(user が None のときのエラーを防ぐ)
        # check_password   :models.py のメソッド。入力と、保存されたハッシュ値を比べる
        if user is not None and user.check_password(password):
            # ログイン状態にして、ホーム画面へ移動する
            login_user(user)
            return redirect(url_for("admin.top"))

        # 名前かパスワードが違うとき。return が無いので、下の render_template に進む
        flash("認証不備です")

    # ここに来るのは「GET で開いた」「入力エラー」「認証失敗」のとき
    #   "home.html" :templates/home.html
    #   form=form   :左は HTML の中で使う名前、右は上で作ったフォーム
    return render_template("home.html", form=form)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆ログアウト◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# logout() 受け取る:なし / 返す:ログイン画面への移動
#
# 実行の流れ(taro がログイン済み)
#   ① GET /admin/logout               ← @login_required を通る
#   ② logout_user()                   ← セッションの '_user_id' が消える
#   ③ flash("ログアウトしました")     ← お知らせを預ける
#   ④ redirect('/admin/')             ← ログイン画面へ移動
#   ⑤ 続けて /admin/top を開くと      ← 未ログインなので、ログイン画面へ移動する
@admin_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("ログアウトしました")
    return redirect(url_for("admin.login"))


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆管理者登録(サインアップ)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# register() 受け取る:なし(入力内容はフォームが受け取る) / 返す:画面、またはログイン画面への移動
#   ログインしていない人も開けるように、@login_required は付けない
#
# 実行の流れ(taro / abc1! を登録)
#   ① POST /admin/register
#   ② form = SignUpForm()              ← form.username.data に 'taro' が入る
#   ③ form.validate_on_submit()        ← True(同じ名前がなく、パスワードの形式も合う)
#   ④ name に 'taro'、password に 'abc1!' が入る
#   ⑤ user = Admin(adminname='taro')   ← まだDBには無い(user.id は None)
#   ⑥ user.set_password('abc1!')       ← user.password にハッシュ値が入る
#   ⑦ db.session.add(user) → commit()  ← admin テーブルに行ができ、user.id が 1 になる
#   ⑧ redirect('/admin/')              ← 「管理者を登録しました」
@admin_bp.route("/register", methods=["GET", "POST"])
def register():
    # SignUpForm():LoginForm を引き継いだフォーム。ユーザー名の重複チェックが追加で働く
    form = SignUpForm()
    if form.validate_on_submit():
        name = form.username.data
        password = form.password.data

        # 管理者1人分のオブジェクトを作る。パスワードは元の文字のまま入れず、ハッシュ値にして入れる
        user = Admin(adminname=name)
        user.set_password(password)

        # add:追加を予約する / commit:確定して、DBに書き込む
        db.session.add(user)
        db.session.commit()

        flash("管理者を登録しました")
        # 登録できたら、そのままログインできるように、ログイン画面へ移動する
        return redirect(url_for("admin.login"))

    # GET で開いた、または入力エラー → 登録画面を表示する
    return render_template("admin/adminregister_form.html", form=form)
