from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "supersecretkey"

# Настройка базы
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
db = SQLAlchemy(app)


# Модель пользователя
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tab_number = db.Column(db.String(8), unique=True, nullable=False)  # табельный номер
    password = db.Column(db.String(200), nullable=False)
    department = db.Column(db.String(2), nullable=False)  # номер отдела (00=общий, 01–20=отделы)
    is_admin = db.Column(db.Boolean, default=False)


# Модель товара
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    department = db.Column(db.String(2), nullable=False)  # "00"=общие товары, иначе отдел


@app.before_request
def init_db():
    if not hasattr(app, 'db_initialized'):
        with app.app_context():
            db.create_all()
        app.db_initialized = True
    admin = User.query.filter_by(tab_number="00000001").first()
    if not admin:
        hashed_password = generate_password_hash("admin", method="sha256")
        admin = User(
            tab_number="00000001",
            password=hashed_password,
            department="01",
            is_admin=True
        )
        db.session.add(admin)
        db.session.commit()


@app.route("/")
def index():
    if "user_id" in session:
        user = User.query.get(session["user_id"])
        return render_template("index.html", user=user)
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        tab_number = request.form["tab_number"]
        password = request.form["password"]
        department = request.form["department"]

        if len(tab_number) != 8 or not tab_number.isdigit():
            return "Табельный номер должен состоять из 8 цифр!"

        if User.query.filter_by(tab_number=tab_number).first():
            return "Пользователь с таким табельным номером уже существует!"

        hashed_password = generate_password_hash(password, method="sha256")
        new_user = User(
            tab_number=tab_number,
            password=hashed_password,
            department=department,
            is_admin=(tab_number == "00000001")
        )
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        tab_number = request.form["tab_number"]
        password = request.form["password"]

        user = User.query.filter_by(tab_number=tab_number).first()
        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            return redirect(url_for("index"))
        return "Неверный логин или пароль!"

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("login"))


@app.route("/catalog")
def catalog():
    if "user_id" not in session:
        return redirect(url_for("login"))
    user = User.query.get(session["user_id"])

    common_products = Product.query.filter_by(department="00").all()

    if user.is_admin:
        department_products = {}
        for i in range(1, 21):
            dept_id = f"{i:02d}"
            department_products[dept_id] = Product.query.filter_by(department=dept_id).all()
        return render_template("catalog_admin.html",
                               common_products=common_products,
                               department_products=department_products)

    else:
        products = Product.query.filter_by(department=user.department).all()
        return render_template("catalog.html",
                               common_products=common_products,
                               products=products,
                               department=user.department)


@app.route("/admin", methods=["GET", "POST"])
def admin_panel():
    if "user_id" not in session:
        return redirect(url_for("login"))
    user = User.query.get(session["user_id"])
    if not user.is_admin:
        return "Нет доступа!"

    if request.method == "POST":
        name = request.form["name"]
        price = request.form["price"]
        department = request.form["department"]
        product = Product(name=name, price=int(price), department=department)
        db.session.add(product)
        db.session.commit()
        return redirect(url_for("admin_panel"))

    products = Product.query.all()
    return render_template("admin.html", products=products)


@app.route("/delete_product/<int:product_id>")
def delete_product(product_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    user = User.query.get(session["user_id"])
    if not user.is_admin:
        return "Нет доступа!"

    product = Product.query.get(product_id)
    if product:
        db.session.delete(product)
        db.session.commit()
    return redirect(url_for("admin_panel"))


if __name__ == "__main__":
    app.run(debug=True)
