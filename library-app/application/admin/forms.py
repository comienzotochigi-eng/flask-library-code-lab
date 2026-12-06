# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆admin/forms.py:管理者用のフォーム(入力欄の設計図)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ■ ログイン画面と管理者登録画面の、入力欄と入力チェックを書くファイル ■
#
# 入力チェックの流れ
#   ① views.py の form = LoginForm()        ← 送信されたときは、入力した文字が各欄に入る
#   ② form.validate_on_submit()             ← 欄ごとに validators → validate_欄名 の順に調べる
#   ③ エラーがあれば form.欄名.errors に文が入り、画面の欄の下に出る

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆FlaskForm 【クラス】Flask用のフォームの土台◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#   下の class LoginForm(FlaskForm) のように、「継承」して使う
#   validate_on_submit()、hidden_tag()、form.username.data などの機能が、継承で使える
# ■ CSRF対策つきとは?
#   CSRF(シーサーフ)= 悪意のある別のサイトが、ログイン中の人になりすまして、
#   このアプリに、勝手にデータを送信してくる攻撃のこと。
#   FlaskForm は、フォームを表示するときに「合言葉(CSRFトークン)」を作って、
#   隠し欄(hidden_tag())に入れる。送信されたとき、合言葉が合っているかを調べる。
from flask_wtf import FlaskForm

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆入力欄の部品(WTForms)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】HTML の <input> を作るための部品(クラス)
#   StringField   :1行の文字の入力欄(<input type="text">)
#   SubmitField   :送信ボタン(<input type="submit">)
#   PasswordField :パスワード用の入力欄(<input type="password">。入力した文字が「●」で隠れる)
#   username = StringField('ラベル', validators=[…]) のように、クラスの変数に代入して欄を作る
from wtforms import StringField, SubmitField, PasswordField

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆入力チェックの部品(WTForms の validators)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】
#   DataRequired    【クラス】空の入力をエラーにする(空白だけもエラー)
#   Length          【クラス】文字数をチェックする。Length(4, 10, '文') = 4文字以上10文字以内
#   ValidationError 【例外】「入力が正しくない」と知らせるために、自分で raise する。
#                   raise すると、その文が画面のエラー表示になる
from wtforms.validators import DataRequired, Length, ValidationError

# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆Admin 【クラス】管理者テーブルの設計図(models.py)◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# 【役割】入力されたユーザー名が、データベースに登録済みかを調べるのに使う
#     user = Admin.query.filter_by(adminname=username.data).first()   ← validate_username
from models import Admin


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆ログイン用のフォーム◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# class LoginForm(FlaskForm) 【クラス】FlaskForm を継承する → フォームの設計図になる
#   使う場所:admin/views.py の login()、templates/home.html
class LoginForm(FlaskForm):

    # username 【欄】ユーザー名の入力欄
    #   'ユーザー名：'     :画面に出る見出し
    #   validators=[...]   :入力チェックのリスト。DataRequired の文は、空のときのメッセージ
    #   変数名 username は、views.py では form.username.data、HTML では form.username と書く
    username = StringField('ユーザー名：', validators=[DataRequired('ユーザー名は必須入力です')])

    # password 【欄】パスワードの入力欄
    #   Length(4, 10, '…') :4文字以上10文字以内でなければエラー(空は0文字なので、ここでエラー)
    password = PasswordField('パスワード：', validators=[Length(4, 10, 'パスワードの長さは4文字以上10文字以内です')])

    # submit 【ボタン】送信ボタン。'ログイン' が、ボタンに表示される文字
    submit = SubmitField('ログイン')

    # validate_password(self, password) 【自分で書くバリデータ】パスワードの形式チェック
    #   「validate_ + 欄の名前」という名前で書くと、その欄(password)のチェックとして呼ばれる(WTForms の仕様)
    #   受け取るもの:self(このフォーム)、password(password 欄。password.data が入力された文字)
    #   返すもの   :何も返さない。エラーのときだけ ValidationError を raise する
    #   any(条件 for c in password.data)
    #     password.data の文字を1文字ずつ c に入れて条件を調べる。1つでも True なら any は True
    #     c.isalpha()          その文字が英字(日本語の文字も含む)なら True
    #     c.isdigit()          その文字が数字なら True
    #     c in '!@#$%^&*()'    その文字が、この記号の中にあれば True
    #
    # 実行の流れ(password 欄に入力された値ごと)
    #   ケース1:'abc1!'
    #     ① any(c.isalpha() ...)      ← c に 'a' が入って True
    #     ② any(c.isdigit() ...)      ← c に '1' が入って True
    #     ③ any(c in '!@#...' ...)    ← c に '!' が入って True
    #     ④ not (True and True and True) → False  ← if の中に入らない → エラーなし
    #   ケース2:'abc1'(記号なし)
    #     ① ② True、③ どの文字も記号でないので False
    #     ④ not (True and True and False) → True  ← if の中に入る
    #     ⑤ raise ValidationError(...)            ← password.errors に文が入り、画面に出る
    def validate_password(self, password):
        if not (any(c.isalpha() for c in password.data) and
                any(c.isdigit() for c in password.data) and
                any(c in '!@#$%^&*()' for c in password.data)):
            raise ValidationError('パスワードには【英数字と記号：!@#$%^&*()】を含める必要があります')


# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# ◆管理者登録用のフォーム◆
# ＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
# class SignUpForm(LoginForm) 【クラス】LoginForm を継承する
#   継承すると、username、password の欄と validate_password を、書き直さずにそのまま使える
#   使う場所:admin/views.py の register()、templates/admin/adminregister_form.html
class SignUpForm(LoginForm):

    # submit 【欄の上書き】同じ名前 submit で書き直すと、親のボタンが置き換わる
    #   登録画面のボタンの文字が「サインアップ」になる
    submit = SubmitField('サインアップ')

    # validate_username(self, username) 【自分で書くバリデータ】ユーザー名の重複チェック
    #   受け取るもの:self(このフォーム)、username(username 欄)
    #   返すもの   :エラーのときだけ ValidationError を raise する
    #   Admin.query.filter_by(adminname=username.data).first()
    #     → フォームのusernameに入力された内容を、データベース(adminテーブル)のadminnameと照合する
    #       filter_by(adminname=…):検索条件を指定する(ここでは、まだ検索しない)
    #       .first()              :検索を実行して、最初の1件を取り出す。同じ名前が無ければ None
    #   if user: → 同じ名前があった(None ではない)ときだけ、エラーにする
    #   なぜ LoginForm には無い? → ログインは「いる人」で入る画面。登録だけが「いない人」を確認する
    #
    # 実行の流れ(taro = id 1 が登録されている状態で、登録画面から送信)
    #   ケース1:username に 'taro'
    #     ① Admin.query.filter_by(adminname='taro').first()  ← 'taro' を adminname と照合する → user に id=1 の taro が入る
    #     ② if user:                                         ← True
    #     ③ raise ValidationError('そのユーザー名は既に使用されています')
    #   ケース2:username に 'hanako'
    #     ① ...first()    ← 同じ名前が無いので、user に None が入る
    #     ② if user:      ← False → エラーなし(登録に進む)
    def validate_username(self, username):
        user = Admin.query.filter_by(adminname=username.data).first()
        if user:
            raise ValidationError('そのユーザー名は既に使用されています')
