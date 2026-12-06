# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆books/views.py:本の機能(一覧・新規登録・編集・削除)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# URL(/books/…)が開かれたときに動く関数(ビュー関数)を、書くファイル。
#
#   URL                        関数        すること
#   /books/                    book_list   一覧
#   /books/new                 new         新規登録
#   /books/<book_id>/edit      edit        編集
#   /books/<book_id>/delete    delete      削除(貸出中は削除できない)

# flask の Blueprint、render_template、redirect、url_for、flash
#   【役割】Blueprint :機能のまとまりを作るクラス / render_template :HTMLに値を埋めて、画面として返す関数
#           redirect :別のURLへ移動させる(302)/ url_for :「Blueprint名.関数名」から、URLを作る
#           flash :次の画面に、一度だけ出すお知らせ
from flask import Blueprint, render_template, redirect, url_for, flash

# models.py の db、Books、Borrows
#   【役割】db      :DBへの書き込み(add、delete、commit)に使う道具箱
#           Books   :本の表の設計図(検索・作成・削除に使う)
#           Borrows :貸出の表の設計図(delete() で、貸出中かを調べる)
from models import db, Books, Borrows

# application/books/forms.py の BookForm
#   【役割】本の入力欄と、入力チェックを持つ、フォームクラス
from application.books.forms import BookForm

# flask_login の login_required(デコレータ)
#   【役割】ログインしていない人が画面を開こうとしたら、ログイン画面へ移動させる
from flask_login import login_required

# books_bp 【Blueprint のオブジェクト】本の機能のまとまり
#   'books'             :この Blueprint の名前。url_for('books.edit', …) のように「名前.関数名」で使う
#   __name__            :このファイルの名前
#   url_prefix='/books' :全URLの先頭に付く。route("/") は /books/ に、route("/new") は /books/new になる
books_bp = Blueprint('books', __name__, url_prefix='/books')


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆本の一覧(URL: /books/)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# book_list() 受け取る:なし / 返す:一覧画面のHTML
#
# 実行の流れ(本 1「買い物」、本 2「会議」が登録されている)
#   ① @login_required が、current_user を確認する
#   ② books = Books.query.all()      ← books に [本 1, 本 2] のリストが入る
#   ③ render_template("books/list.html", books=books)
#        ← list.html の {% for book in books %} が2回まわる(1周目 本 1、2周目 本 2)
#   ④ 一覧のHTMLが、ブラウザに返る
@books_bp.route("/")
@login_required
def book_list():
    # データベース(booksテーブル)の本を全部取り出して、リストにする
    #   Books.query は「books テーブルを検索する入口」。.all() は検索を実行して、全部をリストで返す
    books = Books.query.all()

    # 左の books は HTML の中で使う名前、右の books は上で取り出したリスト
    return render_template("books/list.html", books=books)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆本の新規登録(URL: /books/new)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# methods=["GET", "POST"] :画面を見る(GET)と、フォームを送信する(POST)の、両方を受け付ける
# new() 受け取る:なし(入力内容はフォームが受け取る) / 返す:登録画面、または一覧への移動
#
# 実行の流れ(買い物 / x / 小説 / 在庫 '2' を登録)
#   ① POST /books/new
#   ② form = BookForm()             ← form.title.data に '買い物'、form.stock.data に 2(整数)が入る
#   ③ form.validate_on_submit()     ← True
#   ④ title に '買い物'、author に 'x'、genre に '小説'、stock に 2 が入る
#   ⑤ newbook = Books(...)          ← まだDBに無い(newbook.book_id は None)
#   ⑥ db.session.add(newbook)       ← 追加を予約する
#   ⑦ db.session.commit()           ← DBに書き込む。newbook.book_id が 1 になる
#   ⑧ redirect('/books/')           ← 「本を登録しました」
@books_bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    # POST のときは、送られた値が form の欄に入る。GET のときは、空のフォーム
    form = BookForm()

    # 送信されていて、ルールにすべて合格したときだけ True(ルールは forms.py)
    if form.validate_on_submit():
        # 入力された値を、取り出す
        title = form.title.data
        author = form.author.data
        genre = form.genre.data
        stock = form.stock.data

        # 新しい本のオブジェクトを作る
        #   title=title など:左は Books の列の名前、右は上で取り出した値。book_id は渡さない(DBが付ける)
        newbook = Books(title=title, author=author, genre=genre, stock=stock)

        # add:追加を予約する / commit:確定して、DBに書き込む(INSERT)
        db.session.add(newbook)
        db.session.commit()

        flash("本を登録しました")
        return redirect(url_for("books.book_list"))

    # GET のとき、入力にエラーがあったときは、登録画面を表示する
    return render_template("books/new.html", form=form)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆本の編集(URL: /books/<book_id>/edit。例:/books/1/edit)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# "/<int:book_id>/edit":URLの数字を整数にして、book_id という名前で、関数に渡す
#   整数にできない文字('abc' など)は、URLが合わない扱いになり、404 になる
# edit(book_id) 受け取る:book_id(URLの数字) / 返す:編集画面、または一覧への移動
#
# 実行の流れ(画面を開く:GET /books/1/edit)
#   ① edit(1)                        ← book_id に 1 が入る
#   ② book = ...get_or_404(1)        ← book に本 1「買い物」が入る
#   ③ form = BookForm(obj=book)      ← form.title.data に '買い物'、form.stock.data に 2 が入る
#   ④ form.editing_id = 1
#   ⑤ validate_on_submit()           ← GET なので False
#   ⑥ render_template(...)           ← 今の値が入った編集画面
# 実行の流れ(在庫を 5 にして送信:POST /books/1/edit)
#   ③ form = BookForm(obj=book)      ← 送られた値が優先され、form.stock.data に 5 が入る
#   ④ form.editing_id = 1
#   ⑤ validate_on_submit()           ← True(重複チェックは、自分自身を除く)
#   ⑥ book.stock = 5 などを代入      ← この時点では、DBは 2 のまま
#   ⑦ db.session.commit()            ← DBの在庫が 5 になる(UPDATE)
#   ⑧ redirect('/books/')            ← 「本を更新しました」
@books_bp.route("/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def edit(book_id):
    # URLの番号(book_id)を、データベース(booksテーブル)のbook_idと照合して、本を取り出す
    #   同じ番号が無ければ、404 を返して、ここで終わる
    #   get_or_404 の中身(Flask-SQLAlchemy):
    #       rv = self.get(ident)                    ← 番号を主キーと照合して、結果を rv に入れる(無ければ None)
    #       if rv is None:
    #           abort(404, description=description) ← 無ければ、ここで止めて 404
    #       return rv                               ← あれば、その本を返す
    book = Books.query.get_or_404(book_id)

    # obj=book:本の属性(title など)を、同じ名前の欄の「初期値」にする
    #   送信されたときは、送られた値のほうが優先される
    form = BookForm(obj=book)
    # 編集中の本のIDを覚えさせる(forms.py の validate_author が、自分自身を除くのに使う)
    form.editing_id = book.book_id

    if form.validate_on_submit():
        # 本の各項目を、入力された値で書き換える
        #   book はDBから取り出した行なので、add は不要。SQLAlchemy が変更を見つける
        book.title = form.title.data
        book.author = form.author.data
        book.genre = form.genre.data
        book.stock = form.stock.data

        # 変更を、DBに確定する
        db.session.commit()

        flash("本を更新しました")
        return redirect(url_for("books.book_list"))

    # book=book:edit.html が、フォームの送信先URLを作るのに book.book_id を使う
    return render_template("books/edit.html", form=form, book=book)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆本の削除(URL: /books/<book_id>/delete)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# methods を書いていないので、GET だけ(一覧の「削除」リンクを押すと、すぐ動く)
# delete(book_id) 受け取る:book_id(URLの数字) / 返す:一覧への移動
#   貸出中の本を消すと、返却のときに本が見つからずエラーになるので、先に調べて止める
#
# 実行の流れ(本 1 が貸出中)
#   ① book = ...get_or_404(1)        ← book に本 1 が入る
#   ② borrowing = ...first()         ← 返却日が空の貸出があるので、borrowing に入る
#   ③ if borrowing:                  ← True
#   ④ redirect('/books/')            ← 「貸出中の本は削除できません」。本は残る
# 実行の流れ(本 2 は貸出中でない)
#   ② borrowing = ...first()         ← 返却日が空の貸出は無いので None
#   ③ if borrowing:                  ← False
#   ④ db.session.delete(book) → commit()   ← books テーブルから本 2 が消える
#   ⑤ redirect('/books/')            ← 「本を削除しました」
@books_bp.route("/<int:book_id>/delete")
@login_required
def delete(book_id):
    # URLの番号(book_id)を、booksテーブルのbook_idと照合して、削除する本を取り出す。同じ番号が無ければ 404
    book = Books.query.get_or_404(book_id)

    # 削除する本の番号(book_id)を、borrowsテーブルのbook_idと照合して、まだ返却されていない貸出を1件取り出す
    #   filter に条件を2つ書くと、両方に当てはまるものだけが対象になる
    #   Borrows.returned_date.is_(None):「返却日が空(NULL)」という条件
    borrowing = Borrows.query.filter(
        Borrows.book_id == book.book_id,
        Borrows.returned_date.is_(None),
    ).first()
    if borrowing:
        flash("貸出中の本は削除できません")
        return redirect(url_for("books.book_list"))

    # delete:削除を予約する / commit:確定して、DBから消す(DELETE)
    db.session.delete(book)
    db.session.commit()
    flash("本を削除しました")
    return redirect(url_for("books.book_list"))
