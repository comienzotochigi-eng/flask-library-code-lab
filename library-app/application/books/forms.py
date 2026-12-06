# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆books/forms.py:本のフォーム(新規登録・編集)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 本の登録画面と編集画面の、「入力欄の設計図」と「入力チェック」を書くファイル。
# 登録(new)と編集(edit)で、同じフォーム(BookForm)を使い回す。

# flask_wtf の FlaskForm(クラス)
#   【役割】フォームクラスの、元になるクラス。CSRF対策(合言葉の発行と確認)を、自動で行う
#     class BookForm(FlaskForm):      ← validate_on_submit()、hidden_tag() が使えるようになる
from flask_wtf import FlaskForm

# wtforms の StringField、SubmitField、IntegerField(3つとも、クラス)
#   【役割】StringField :1行の文字の入力欄(題名、著者、ジャンル)
#           IntegerField:整数の入力欄(在庫)。送られた文字 '2' を、整数 2 に直して持つ。整数にできない文字はエラーになる
#           SubmitField :送信ボタン
from wtforms import StringField, SubmitField, IntegerField

# wtforms.validators の DataRequired、InputRequired、NumberRange、ValidationError
#   【役割】DataRequired   :空の入力をエラーにする。「空」とは、何も入っていない、または空白だけ(数の 0 も空とみなす)
#           InputRequired  :「何も送られてこなかった」ときだけエラーにする。0 は入力があるので通る
#           NumberRange    :数の範囲をチェックする → NumberRange(min=0, message='…') = 0以上
#           ValidationError:自分で書くチェックで、入力の誤りを知らせる例外
from wtforms.validators import DataRequired, InputRequired, NumberRange, ValidationError

# models.py の Books(クラス)
#   【役割】入力された題名と著者の本が、データベースに登録済みかを調べるのに使う
#     book = Books.query.filter_by(title=…, author=…).first()   ← validate_author
from models import Books


# BookForm = 本の入力欄の設計図(登録と編集の、両方で使う)
# 【種類】クラス(FlaskForm を継承)
#   使う場所:books/views.py の new() と edit()、templates/books/new.html と edit.html
class BookForm(FlaskForm):

    # editing_id 【クラスの変数】いま編集している本のID
    #   【役割】重複チェックで、編集中の本そのものを除くために使う
    #   登録のときは None のまま。編集のときは views.py の edit() が、form.editing_id = book.book_id と入れる
    #   StringField などではないので、画面の入力欄にはならない
    editing_id = None

    # 題名の入力欄(必須)
    title = StringField('タイトル：', validators=[DataRequired('タイトルは必須入力です')])

    # 著者の入力欄(必須)
    author = StringField('著者：', validators=[DataRequired('著者は必須入力です')])

    # ジャンルの入力欄(チェックなし。空でも登録できる)
    genre = StringField('ジャンル：')

    # 在庫の入力欄(必須、0以上)
    #   DataRequired ではなく InputRequired を使うのは、在庫 0 の本を登録できるようにするため
    stock = IntegerField('在庫：', validators=[
        InputRequired('在庫数は必須入力です'),
        NumberRange(min=0, message='在庫数は0以上で入力してください'),
    ])

    # 送信ボタン。'登録' はボタンの文字(編集画面でも同じ)
    submit = SubmitField('登録')

    # validate_author(self, author) 【自分で書くバリデータ】同じ本(題名と著者が同じ)の重複チェック
    #   「validate_ + 欄の名前」なので、author 欄のチェックとして呼ばれる(WTForms の仕様)
    #   受け取るもの:self(このフォーム)、author(author 欄。author.data が入力された著者)
    #   返すもの   :エラーのときだけ ValidationError を raise する
    #   filter_by(title=self.title.data, author=author.data).first()
    #     → フォームに入力された題名と著者を、データベース(booksテーブル)の title と author と照合する
    #       両方が同じ本があれば、1件取り出す(無ければ None)
    #   book and book.book_id != self.editing_id
    #     → 同じ本があって、しかも編集中の本ではないときだけエラー
    #
    # 実行の流れ(本 1「買い物」/ 著者 x が登録されている)
    #   ケース1:新規登録で 買い物 / x を送信
    #     ① book = ...first()          ← 題名も著者も同じ本がある → book に本 1 が入る
    #     ② book.book_id != editing_id ← 1 != None → True
    #     ③ raise ValidationError      ← 登録されない
    #   ケース2:本 1 の編集で、在庫だけ変える
    #     ① book = ...first()          ← book に本 1(自分自身)が入る
    #     ② 1 != 1                     ← False → エラーなし(更新できる)
    #   ケース3:新規登録で 会議 / y を送信
    #     ① book = ...first()          ← 題名も著者も同じ本は無いので None
    #     ② if book ...                ← False → エラーなし
    def validate_author(self, author):
        book = Books.query.filter_by(title=self.title.data, author=author.data).first()
        if book and book.book_id != self.editing_id:
            raise ValidationError('同じタイトルと著者の本は、すでに登録されています')
