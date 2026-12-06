"""教材用の初期データ(サンドボックスの中のDBだけに入る。元のアプリのDBは変わらない)

「作る順番」の途中のステップ(まだ models.py だけ、など)でも動くように、無い部分は飛ばす。
"""


def seed(app):
    import models

    models.db.create_all()
    db = models.db
    Admin = getattr(models, "Admin", None)
    if Admin is not None and not Admin.query.filter_by(adminname="demo").first():
        admin = Admin(adminname="demo")
        admin.set_password("demo1!")
        db.session.add(admin)
    User = getattr(models, "User", None)
    if User is not None and User.query.count() == 0:
        db.session.add(User(name="山田太郎", email="yamada@example.com"))
        db.session.add(User(name="佐藤花子", email="sato@example.com"))
    Books = getattr(models, "Books", None)
    if Books is not None and Books.query.count() == 0:
        db.session.add(Books(title="吾輩は猫である", author="夏目漱石", genre="小説", stock=2))
        db.session.add(Books(title="走れメロス", author="太宰治", genre="小説", stock=1))
        db.session.add(Books(title="銀河鉄道の夜", author="宮沢賢治", genre="童話", stock=0))
    db.session.commit()
