# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆users/forms.py:利用者のフォーム(新規登録・編集)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 利用者(本を借りる人)の登録画面と編集画面の、「入力欄の設計図」と「入力チェック」を書くファイル。
# 登録(new)と編集(edit)で、同じフォーム(UserForm)を使い回す。作りは books/forms.py の BookForm と似ている。

# flask_wtf の FlaskForm(クラス)
#   【役割】フォームクラスの、元になるクラス。CSRF対策(合言葉の発行と確認)を、自動で行う
#     class UserForm(FlaskForm):      ← validate_on_submit()、hidden_tag() が使えるようになる
from flask_wtf import FlaskForm

# wtforms の StringField、SubmitField、EmailField(3つとも、クラス)
#   【役割】StringField :1行の文字の入力欄(お名前)
#           EmailField  :メールアドレス用の入力欄。画面では type="email" になる(見た目を決めるだけ)
#           SubmitField :送信ボタン
from wtforms import StringField, SubmitField, EmailField

# wtforms.validators の DataRequired、Email、ValidationError
#   【役割】DataRequired   :空の入力をエラーにする
#           Email          :メールアドレスの形(@ があるか、など)を調べる。email_validator という部品を使う
#           ValidationError:自分で書くチェックで、入力の誤りを知らせる例外
from wtforms.validators import DataRequired, Email, ValidationError

# models.py の User(クラス)
#   【役割】入力されたメールアドレスが、データベースに登録済みかを調べるのに使う
#     user = User.query.filter_by(email=email.data).first()   ← validate_email
from models import User


# UserForm = 利用者の入力欄の設計図(登録と編集の、両方で使う)
# 【種類】クラス(FlaskForm を継承)
#   使う場所:users/views.py の new() と edit()、templates/users/new.html と edit.html
class UserForm(FlaskForm):

    # editing_id 【クラスの変数】いま編集している利用者のID
    #   登録のときは None のまま。編集のときは views.py の edit() が、form.editing_id = user.user_id と入れる
    #   StringField などではないので、画面の入力欄にはならない
    editing_id = None

    # お名前の入力欄(必須)。同じ名前の人は登録できる
    name = StringField('お名前：', validators=[DataRequired('名前は必須入力です')])

    # メールアドレスの入力欄
    #   validators は、書いた順に調べる:① 空でないか → ② メールの形か
    email = EmailField('メール：', validators=[
        DataRequired('メールは必須入力です'),
        Email('メールアドレスの形で入力してください'),
    ])

    # 送信ボタン
    submit = SubmitField('登録')

    # validate_email(self, email) 【自分で書くバリデータ】メールアドレスの重複チェック
    #   「validate_ + 欄の名前」なので、email 欄のチェックとして呼ばれる(WTForms の仕様)
    #   受け取るもの:self(このフォーム)、email(email 欄。email.data が入力された文字)
    #   返すもの   :エラーのときだけ ValidationError を raise する
    #   User.query.filter_by(email=email.data).first()
    #     → フォームのemailに入力された内容を、データベース(usersテーブル)のemailと照合する
    #       同じメールがあれば、1件取り出す(無ければ None)
    #   user and user.user_id != self.editing_id
    #     → 同じメールの人がいて、しかも編集中の本人ではないときだけエラー
    #
    # 実行の流れ(花子 = 利用者 1、h@a.com が登録されている)
    #   ケース1:新規登録で h@a.com を送信
    #     ① user = ...first()          ← 'h@a.com' を email と照合する → user に花子が入る
    #     ② 1 != None                  ← True
    #     ③ raise ValidationError      ← 登録されない
    #   ケース2:花子の編集で、名前だけ変える
    #     ① user = ...first()          ← user に花子(本人)が入る
    #     ② 1 != 1                     ← False → エラーなし(更新できる)
    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user and user.user_id != self.editing_id:
            raise ValidationError('そのメールアドレスはすでに登録されています')
