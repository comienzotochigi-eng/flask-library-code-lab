# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆borrow/forms.py:貸出のフォーム(入力欄の設計図)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 「利用者」と「本」を、プルダウンで選んで貸し出す画面の、フォームを書いたファイル。
#
# 連携先
#   BorrowForm → borrow/views.py の new() が使う。画面は templates/borrow/new.html
#   プルダウンの選択肢(choices)はDBの中身から作るため、ここでは書かず、views.py の new() で入れる

# FlaskForm 【クラス】フォームの土台。下の BorrowForm を作るときに、継承して使う
#     class BorrowForm(FlaskForm):      ← validate_on_submit()、hidden_tag()、CSRF対策が使えるようになる
from flask_wtf import FlaskForm

# SelectField、SubmitField:貸出画面に置く、欄の部品(WTForms)
#   SelectField 【クラス】プルダウン(選択肢から1つ選ぶ欄)。HTMLでは <select><option>…</option></select>
#       user_id = SelectField('利用者：', ...)   ← 借りる利用者を選ぶ欄
#       book_id = SelectField('本：', ...)       ← 貸す本を選ぶ欄
#     登録されている利用者と本の中からだけ選ばせるため、文字の入力欄ではなくプルダウンにする
#   SubmitField 【クラス】送信ボタン
from wtforms import SubmitField, SelectField

# InputRequired、ValidationError:入力チェックの部品
#   InputRequired   【クラス】「何も送られなかった」ときにエラーにする。2つのプルダウンに使う
#   ValidationError 【例外】自分で書くチェックで、エラーを知らせる(raise する)
from wtforms.validators import InputRequired, ValidationError

# Books 【クラス】本テーブルの設計図(models.py)。在庫を調べるため
#     book = Books.query.get(book_id.data)     ← validate_book_id
from models import Books


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆本の貸出用のフォーム◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
class BorrowForm(FlaskForm):

    # SelectField('見出し', coerce=int, validators=[...]) 【欄】プルダウン
    #   choices(選択肢):views.py の new() で入れる
    #     (値, 画面に出る文字) の組のリスト。例:[(1, '買い物（在庫:2）'), (2, '会議（在庫:0）')]
    #   coerce=int:ブラウザから届く値は文字列('1')。int() で整数(1)に変えて、data に入れる
    #   InputRequired:何も選ばれなかったときのエラー
    user_id = SelectField('利用者：', coerce=int, validators=[InputRequired('利用者を選択してください')])
    book_id = SelectField('本：', coerce=int, validators=[InputRequired('本を選択してください')])

    # submit 【ボタン】'貸出' と表示される
    submit = SubmitField('貸出')

    # validate_book_id(self, book_id) 【自分で書くバリデータ】在庫チェック
    #   「validate_ + 欄の名前」なので、book_id 欄のチェックとして呼ばれる
    #   受け取るもの:self(このフォーム)、book_id(book_id 欄。book_id.data が、選ばれた本のID(整数))
    #   返すもの   :エラーのときだけ ValidationError を raise する
    #   Books.query.get(book_id.data):選ばれた本の番号を、booksテーブルのbook_idと照合して、その本を取り出す(無ければ None)
    #   book is None or book.stock <= 0:本が無い、または在庫が 0 以下のときエラー
    #     or の左が True なら右(book.stock)は調べない → book が None でもエラーにならない
    #
    # 実行の流れ(本 1「買い物」在庫2、本 2「会議」在庫0)
    #   ケース1:本 1 を選んで送信(book_id.data は 1)
    #     ① book = Books.query.get(1)    ← book に「買い物」が入る(stock は 2)
    #     ② None か、2 <= 0              ← どちらも False → エラーなし
    #   ケース2:本 2 を選んで送信(book_id.data は 2)
    #     ① book = Books.query.get(2)    ← book に「会議」が入る(stock は 0)
    #     ② 0 <= 0                       ← True
    #     ③ raise ValidationError(...)   ← 画面に出て、貸出は作られない
    #   ケース3:選択肢に無い値(99)を送った場合
    #     SelectField の標準のチェックが「Not a valid choice.」のエラーにする
    #     続けて validate_book_id も動き、本が無い(None)ので、在庫のエラーも一緒に出る
    def validate_book_id(self, book_id):
        book = Books.query.get(book_id.data)
        if book is None or book.stock <= 0:
            raise ValidationError('この本は在庫がないため、貸し出せません。')
