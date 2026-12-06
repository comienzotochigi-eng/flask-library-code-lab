# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆borrow/views.py:貸出のビュー(貸出中一覧・新規貸出・返却)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 本の貸出・返却に関する「どのURLを開いたら、何をするか」を書くファイル。
#
#   URL                             関数          すること
#   /borrow/                        borrow_list   貸出中の一覧
#   /borrow/new                     new           貸出
#   /borrow/<borrows_id>/return     return_book   返却

# Blueprint、render_template、redirect、url_for、flash:Flask 本体から読み込む
#   Blueprint       :下の borrow_bp を作る
#   render_template :HTMLに値を入れて画面にする     render_template("borrow/active.html", borrows=borrows)
#   redirect、url_for:別のURLへ移動する             redirect(url_for("borrow.borrow_list"))
#   flash           :次の画面に1回だけ出すお知らせ  flash("貸出しました")
from flask import Blueprint, render_template, redirect, url_for, flash

# ----------------------------------------
# db、User、Books、Borrows:models.py から読み込む
# ----------------------------------------
# db      【SQLAlchemyのオブジェクト】DBへの書き込みに使う
#     db.session.add(newborrow)     ← new():貸出の記録の追加を予約する
#     db.session.commit()           ← new()、return_book():確定して、DBに書き込む
# User    【クラス】利用者テーブル。貸出画面の「利用者」の選択肢を作るのに使う
#     form.user_id.choices = [(u.user_id, u.name) for u in User.query.all()]
# Books   【クラス】本テーブル。「本」の選択肢を作るのと、在庫を減らすのに使う
#     form.book_id.choices = [... for b in Books.query.all()]   ← new():選択肢
#     book = Books.query.get(form.book_id.data)                 ← new():選ばれた番号の本を取り出す
# Borrows 【クラス】貸出テーブル。「一覧」「貸出の記録を作る」「返却する貸出を取り出す」に使う
#     borrows = Borrows.query.filter(Borrows.returned_date.is_(None)).all()   ← borrow_list()
#     newborrow = Borrows(user_id=..., book_id=..., borrowed_date=datetime.now())   ← new()
#     borrow = Borrows.query.get_or_404(borrows_id)                           ← return_book()
from models import db, User, Books, Borrows

# login_required 【デコレータ】下の関数を、ログイン中の人だけが使えるようにする
#   このファイルの3つの関数(borrow_list、new、return_book)の、全部に付けている
#     @login_required
#     def borrow_list():   ← 未ログインの人が /borrow/ を開くと、実行されず、ログイン画面へ移動する(302)
from flask_login import login_required

# BorrowForm 【クラス】貸出画面の「2つのプルダウン」と「入力チェック」(forms.py)。new() で使う
#     form = BorrowForm()                     ← フォームを作る
#     form.user_id.choices = [...]            ← プルダウンの中身を入れる
#     if form.validate_on_submit():           ← 送信されて、チェック(在庫など)に全部通ったら True
#     user_id=form.user_id.data               ← 選ばれた利用者のIDを取り出す
from application.borrow.forms import BorrowForm

# datetime 【クラス】日付と時刻を扱う(Python の標準ライブラリ)。貸出日と返却日に「いま」を入れる
#     borrowed_date=datetime.now(),               ← new():貸出日
#     borrow.returned_date = datetime.now()       ← return_book():返却日
#   datetime.now() 【メソッド】「いま」の日付と時刻を返す
from datetime import datetime

# Blueprint('borrow', __name__, url_prefix='/borrow') 【クラスの呼び出し】
#   名前 'borrow'(url_for('borrow.new') の「borrow」)、全URLの先頭に /borrow が付く
#   戻り値 → borrow_bp(app.py が登録する)
borrow_bp = Blueprint('borrow', __name__, url_prefix='/borrow')


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆貸出中一覧◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# borrow_list() 受け取る:なし / 返す:貸出中一覧のHTML
# Borrows.query.filter(条件).all() 【メソッドをつなげる】
#   filter(条件):検索条件を指定する(ここでは、まだ検索しない)
#   Borrows.returned_date.is_(None):「返却日が空(NULL)」という条件。SQL では WHERE returned_date IS NULL
#   .all():検索を実行して、条件に合うものを全部、リストで返す
#
# 実行の流れ(貸出 1:花子が本 1「買い物」を借りて、返却日は空)
#   ① GET /borrow/                     ← @login_required を通る
#   ② borrows = ...all()               ← borrows に [貸出 1] のリストが入る
#   ③ render_template("borrow/active.html", borrows=borrows)
#        ← active.html で、borrow.user.name(花子)、borrow.book.title(買い物)を表示する
#   ④ 返却したあとで開くと、②が空のリスト [] になり、一覧に出なくなる
@borrow_bp.route("/")
@login_required
def borrow_list():
    borrows = Borrows.query.filter(Borrows.returned_date.is_(None)).all()
    return render_template("borrow/active.html", borrows=borrows)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆新規貸出◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# new() 受け取る:なし(選んだ値はフォームが受け取る) / 返す:貸出画面、または一覧への移動
# プルダウンの選択肢(choices)の作り方
#   [(u.user_id, u.name) for u in User.query.all()] 【リスト内包表記】
#     利用者を1人ずつ u に入れて、(u.user_id, u.name) の組を作り、リストにする
#   f"{b.title}（在庫:{b.stock}）" 【f文字列】{ } の中に、変数の値を埋め込む
#   (値, 画面に出る文字):値(ID)がサーバーに届き、画面には文字が出る
#   選択肢は、チェックで使うので validate_on_submit() より前に入れる
#
# 実行の流れ(本 1「買い物」在庫2、本 2「会議」在庫0、利用者 花子=id 1)
#   ケース1:GET /borrow/new
#     ① form = BorrowForm()          ← 欄はあるが、choices はまだ空
#     ② form.user_id.choices に [(1, '花子')]
#        form.book_id.choices に [(1, '買い物（在庫:2）'), (2, '会議（在庫:0）')] が入る
#     ③ validate_on_submit()         ← GET なので False
#     ④ render_template("borrow/new.html", form=form)  ← プルダウン付きの画面
#   ケース2:POST(user_id='1'、book_id='1')
#     ① form.user_id.data に 1、form.book_id.data に 1(整数)が入る
#     ③ validate_on_submit()         ← True(選択肢の中にあり、在庫もある)
#     ④ newborrow = Borrows(user_id=1, book_id=1, borrowed_date=いま)  ← 返却日は空
#     ⑤ db.session.add(newborrow)    ← 追加の予約
#     ⑥ book = Books.query.get(1)    ← book に「買い物」が入る
#     ⑦ book.stock -= 1              ← 2 → 1
#     ⑧ db.session.commit()          ← ⑤と⑦をまとめて確定(貸出1件、在庫1)
#     ⑨ redirect('/borrow/')         ← 「貸出しました」
#   ケース3:POST(book_id='2')← 在庫 0
#     ③ validate_on_submit()         ← False(「この本は在庫がないため、貸し出せません。」)
#     ④ エラー文つきで貸出画面を出し直す。DBは変わらない
@borrow_bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    form = BorrowForm()

    form.user_id.choices = [(u.user_id, u.name) for u in User.query.all()]
    form.book_id.choices = [(b.book_id, f"{b.title}（在庫:{b.stock}）") for b in Books.query.all()]

    # 送信された、かつ、入力チェック(選択肢の中か、在庫があるか)を通ったときだけ、中に入る
    if form.validate_on_submit():
        # 貸出の記録を1行分つくる
        #   form.user_id.data、form.book_id.data:選ばれた値(整数。coerce=int のため)
        #   borrowed_date=datetime.now():貸出日は「いま」
        #   returned_date は渡さない → 空(NULL)のまま = 貸出中
        newborrow = Borrows(
            user_id=form.user_id.data,
            book_id=form.book_id.data,
            borrowed_date=datetime.now(),
        )
        db.session.add(newborrow)

        # フォームで選ばれた本の番号を、booksテーブルのbook_idと照合して、貸す本を取り出す
        # 貸したので、その本の在庫を1つ減らす(book.stock = book.stock - 1 と同じ)
        book = Books.query.get(form.book_id.data)
        book.stock -= 1

        # 貸出の追加と在庫の変更を、1回の commit でまとめて確定する
        #   → どちらかだけが保存される、という状態にならない
        db.session.commit()
        flash("貸出しました")
        return redirect(url_for("borrow.borrow_list"))

    # GET で開いた、または入力チェックのエラー → 貸出画面を表示する
    return render_template("borrow/new.html", form=form)


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆返却◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# "/<int:borrows_id>/return":URLの数字を整数にして、borrows_id に入れる
#   一覧の「返却」リンク(active.html の url_for('borrow.return_book', borrows_id=...))から開かれる
# return_book(borrows_id) 受け取る:borrows_id(貸出のID) / 返す:一覧への移動
# if borrow.returned_date is None:返却済みの貸出をもう一度開いたとき(戻る・再読み込み)に、
#   在庫が二重に増えるのを防ぐ
# borrow.book.stock += 1:relationship の book で、借りた本のデータを取り出して、在庫を1つ増やす
#
# 実行の流れ(貸出 1:花子が本 1 を借りた。在庫は 1)
#   ケース1:1回目 GET /borrow/1/return
#     ① borrow = ...get_or_404(1)       ← borrow に貸出 1 が入る(returned_date は None)
#     ② borrow.returned_date is None    ← True
#     ③ borrow.returned_date に「いま」が入る
#     ④ borrow.book.stock += 1          ← borrow.book は本 1「買い物」。在庫 1 → 2
#     ⑤ db.session.commit()             ← 確定
#     ⑥ redirect('/borrow/')            ← 「返却しました」。貸出 1 は一覧から消える
#   ケース2:2回目 GET /borrow/1/return
#     ② borrow.returned_date is None    ← False → if の中に入らない。在庫は 2 のまま
#     ③ redirect('/borrow/')            ← 何もせず、一覧へ移動
#   ケース3:無い貸出ID(99)           ← get_or_404 が 404 を返して止まる
@borrow_bp.route("/<int:borrows_id>/return")
@login_required
def return_book(borrows_id):
    borrow = Borrows.query.get_or_404(borrows_id)
    if borrow.returned_date is None:
        borrow.returned_date = datetime.now()
        borrow.book.stock += 1
        db.session.commit()
        flash("返却しました")
    return redirect(url_for("borrow.borrow_list"))
