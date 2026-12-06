# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆users/views.py:利用者の機能(一覧・新規登録・編集・削除)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# URL(/users/…)が開かれたときに動く関数(ビュー関数)を、書くファイル。
# 「利用者」は本を借りる人。ログインする「管理者」とは別のもの(models.py を参照)。
#
#   URL                        関数        すること
#   /users/                    user_list   一覧
#   /users/new                 new         新規登録
#   /users/<user_id>/edit      edit        編集
#   /users/<user_id>/delete    delete      削除(本を借りている間は削除できない)

# flask の Blueprint、render_template、redirect、url_for、flash
#   【役割】Blueprint :機能のまとまりを作るクラス / render_template :HTMLに値を埋めて、画面として返す関数
#           redirect :別のURLへ移動させる(302)/ url_for :「Blueprint名.関数名」から、URLを作る
#           flash :次の画面に、一度だけ出すお知らせ
from flask import Blueprint, render_template, redirect, url_for, flash

# models.py の db、User、Borrows
#   【役割】db      :DBへの書き込みに使う道具箱
#           User    :利用者の表の設計図(検索・作成・削除に使う)
#           Borrows :貸出の表の設計図(delete() で、本を借りているかを調べる)
from models import db, User, Borrows

# application/users/forms.py の UserForm
#   【役割】利用者の入力欄と、入力チェックを持つ、フォームクラス
from application.users.forms import UserForm

# flask_login の login_required(デコレータ)
#   【役割】ログインしていない人が画面を開こうとしたら、ログイン画面へ移動させる
from flask_login import login_required

# users_bp 【Blueprint のオブジェクト】利用者の機能のまとまり
#   'users'             :この Blueprint の名前。url_for('users.edit', …) のように使う
#   __name__            :このファイルの名前
#   url_prefix='/users' :全URLの先頭に付く。route("/new") は /users/new になる
users_bp = Blueprint('users', __name__, url_prefix='/users')


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆利用者の一覧(URL: /users/)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# user_list() 受け取る:なし / 返す:一覧画面のHTML
#
# 実行の流れ(花子 = id 1、次郎 = id 2 が登録されている)
#   ① @login_required が、current_user を確認する
#   ② users = User.query.all()     ← users に [花子, 次郎] のリストが入る(1人もいなければ [])
#   ③ render_template("users/list.html", users=users)
#        ← list.html の {% for user in users %} が2回まわる
#   ④ 一覧のHTMLが、ブラウザに返る
@users_bp.route("/")
@login_required
def user_list():
    users = User.query.all()
    return render_template("users/list.html", users=users)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆利用者の新規登録(URL: /users/new)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# new() 受け取る:なし(入力内容はフォームが受け取る) / 返す:登録画面、または一覧への移動
#
# 実行の流れ(花子 / h@a.com を登録)
#   ① POST /users/new
#   ② form = UserForm()            ← form.name.data に '花子'、form.email.data に 'h@a.com' が入る
#   ③ form.validate_on_submit()    ← True(形式が合い、重複もない)
#   ④ name に '花子'、email に 'h@a.com' が入る
#   ⑤ newuser = User(...)          ← まだDBに無い(newuser.user_id は None)
#   ⑥ db.session.add → commit()    ← users テーブルに行ができ、newuser.user_id が 1 になる
#   ⑦ redirect('/users/')          ← 「利用者を登録しました」
@users_bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    # POST のときは、送られた値が form の欄に入る。GET のときは、空のフォーム
    form = UserForm()

    # 送信されていて、ルールにすべて合格したときだけ True
    if form.validate_on_submit():
        # 入力された値を、取り出す
        name = form.name.data
        email = form.email.data

        # 左は User の列の名前、右は上で取り出した値。user_id は渡さない(DBが付ける)
        newuser = User(name=name, email=email)

        # add:追加を予約する / commit:確定して、DBに書き込む
        db.session.add(newuser)
        db.session.commit()

        flash("利用者を登録しました")
        return redirect(url_for("users.user_list"))

    # GET のとき、入力にエラーがあったときは、登録画面を表示する
    return render_template("users/new.html", form=form)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆利用者の編集(URL: /users/<user_id>/edit。例:/users/1/edit)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# edit(user_id) 受け取る:user_id(URLの数字) / 返す:編集画面、または一覧への移動
#
# 実行の流れ(画面を開く:GET /users/1/edit)
#   ① edit(1)                        ← user_id に 1 が入る
#   ② user = ...get_or_404(1)        ← user に花子が入る(いなければ 404)
#   ③ form = UserForm(obj=user)      ← form.name.data に '花子'、form.email.data に 'h@a.com' が入る
#   ④ form.editing_id = 1
#   ⑤ validate_on_submit()           ← GET なので False → 今の値が入った編集画面
# 実行の流れ(名前を「花子2」にして送信)
#   ③ form = UserForm(obj=user)      ← 送られた値が優先され、form.name.data に '花子2' が入る
#   ⑤ validate_on_submit()           ← True(重複チェックは、本人を除く)
#   ⑥ user.name に '花子2' を代入する
#   ⑦ db.session.commit()            ← DBの名前が '花子2' になる
#   ⑧ redirect('/users/')            ← 「利用者情報を更新しました」
@users_bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
def edit(user_id):
    # URLの番号(user_id)を、データベース(usersテーブル)のuser_idと照合して、利用者を取り出す
    #   同じ番号が無ければ、404 を返して、ここで終わる
    user = User.query.get_or_404(user_id)

    # obj=user:利用者の属性(name、email)を、同じ名前の欄の「初期値」にする
    form = UserForm(obj=user)
    # 編集中の利用者のIDを覚えさせる(forms.py の validate_email が、本人を除くのに使う)
    form.editing_id = user.user_id

    if form.validate_on_submit():
        # 入力された値で書き換える(DBから取り出した行なので、add は不要)
        user.name = form.name.data
        user.email = form.email.data
        db.session.commit()

        flash("利用者情報を更新しました")
        return redirect(url_for("users.user_list"))

    # user=user:edit.html が、フォームの送信先URLを作るのに user.user_id を使う
    return render_template("users/edit.html", form=form, user=user)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆利用者の削除(URL: /users/<user_id>/delete)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# delete(user_id) 受け取る:user_id(URLの数字) / 返す:一覧への移動
#   本を借りている人を消すと、貸出中一覧で誰に貸したか分からなくなるので、先に調べて止める
#
# 実行の流れ(花子が本を借りている)
#   ① user = ...get_or_404(1)        ← user に花子が入る
#   ② borrowing = ...first()         ← 返却日が空の貸出がある
#   ③ if borrowing:                  ← True
#   ④ redirect('/users/')            ← 「本を借りている利用者は削除できません」。花子は残る
# 実行の流れ(全部返却したあと)
#   ② borrowing = ...first()         ← None
#   ③ db.session.delete(user) → commit()   ← users テーブルから花子が消える
#   ④ redirect('/users/')            ← 「利用者を削除しました」
@users_bp.route("/<int:user_id>/delete")
@login_required
def delete(user_id):
    # URLの番号(user_id)を、usersテーブルのuser_idと照合して、削除する利用者を取り出す。同じ番号が無ければ 404
    user = User.query.get_or_404(user_id)

    # 削除する利用者の番号(user_id)を、borrowsテーブルのuser_idと照合して、まだ返却されていない貸出を1件取り出す
    borrowing = Borrows.query.filter(
        Borrows.user_id == user.user_id,
        Borrows.returned_date.is_(None),
    ).first()
    if borrowing:
        flash("本を借りている利用者は削除できません")
        return redirect(url_for("users.user_list"))

    # delete:削除を予約する / commit:確定して、DBから消す
    db.session.delete(user)
    db.session.commit()
    flash("利用者を削除しました")
    return redirect(url_for("users.user_list"))
