from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, DateTime
from flask_login import UserMixin, logout_user, login_required, LoginManager, login_user, current_user
from datetime import datetime
from flask_bcrypt import Bcrypt
from flask import Flask, render_template, redirect, url_for, request, flash
import stripe
import os
from dotenv import load_dotenv

load_dotenv()

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
if not stripe.api_key:
    raise ValueError("Stripe API key not set")

db = SQLAlchemy()
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)
bcrypt = Bcrypt(app)


# MODELS
class User(db.Model, UserMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Product(db.Model):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(300))
    price: Mapped[float] = mapped_column( nullable=False)
    image: Mapped[str] = mapped_column(String(200))  # caminho para a imagem

class CartItem(db.Model):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, db.ForeignKey("users.id"))
    product_id: Mapped[int] = mapped_column(Integer, db.ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer, default=1)

    user = db.relationship("User", backref="cart_items")
    product = db.relationship("Product")

with app.app_context():
    db.create_all()


login_manager = LoginManager(app)
login_manager.login_view = "login"  # rota para onde redirecionar usuários não logados
login_manager.login_message_category = "info"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# ROUTES
@app.route("/")
def home():
    products = db.session.execute(db.select(Product)).scalars().all()
    return render_template("index.html", products=products)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        # Buscar o usuário
        user = db.session.execute(db.select(User).where(User.email == email)).scalar_one_or_none()

        if user and bcrypt.check_password_hash(user.password, password):
            # Login bem-sucedido
            login_user(user)

            # Redireciona para página seguinte se veio de rota protegida
            next_page = request.args.get("next")
            return redirect(next_page) if next_page else redirect(url_for("home"))
        else:
            flash("Login failed. Check email and password.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        # Verificar se o utilizador já existe
        existing_user = db.session.execute(
            db.select(User).where(User.email == email)
        ).scalar_one_or_none()

        if existing_user:
            flash("Email already registered. Please log in.", "error")
            return redirect(url_for("login"))

        # Hash da password
        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        new_user = User(
            name=name,
            email=email,
            password=hashed_password
        )

        db.session.add(new_user)
        db.session.commit()

        flash("Account created successfully! You can now log in.", "success")
        return redirect(url_for("home"))

    return render_template("register.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "error")
        return redirect(url_for("home"))
    return render_template("products.html", product=product)


@app.route("/add_to_cart/<int:product_id>")
@login_required
def add_to_cart(product_id):
    existing_item = db.session.execute(
        db.select(CartItem)
        .where(CartItem.user_id == current_user.id)
        .where(CartItem.product_id == product_id)
    ).scalar_one_or_none()

    if existing_item:
        existing_item.quantity += 1
    else:
        new_item = CartItem(user_id=current_user.id, product_id=product_id)
        db.session.add(new_item)

    db.session.commit()
    flash("Product added to cart!", "success")
    return redirect(url_for("home"))
# Ver carrinho
@app.route("/cart")
@login_required
def cart():
    items = db.session.execute(
        db.select(CartItem).where(CartItem.user_id == current_user.id)
    ).scalars().all()
    total = sum(item.product.price * item.quantity for item in items)
    return render_template("cart.html", items=items, total=total)

# Remover item do carrinho
@app.route("/remove_from_cart/<int:item_id>")
@login_required
def remove_from_cart(item_id):
    item = db.session.get(CartItem, item_id)
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Item removed.", "success")
    return redirect(url_for("cart"))

@app.route("/checkout")
@login_required
def checkout():
    items = db.session.execute(
        db.select(CartItem).where(CartItem.user_id == current_user.id)
    ).scalars().all()
    if not items:
        flash("Cart is empty.", "error")
        return redirect(url_for("products"))

    line_items = [{
        'price_data': {
            'currency': 'usd',
            'product_data': {'name': item.product.name},
            'unit_amount': int(item.product.price * 100),  # cents
        },
        'quantity': item.quantity,
    } for item in items]

    session = stripe.checkout.Session.create(
        payment_method_types=['card'],
        line_items=line_items,
        mode='payment',
        success_url=url_for('checkout_success', _external=True),
        cancel_url=url_for('cart', _external=True)
    )

    return redirect(session.url, code=303)

@app.route("/checkout/success")
@login_required
def checkout_success():
    # Limpar carrinho
    db.session.execute(
        db.delete(CartItem).where(CartItem.user_id == current_user.id)
    )
    db.session.commit()
    flash("Payment successful! Your order has been placed.", "success")
    return redirect(url_for("products"))


#@app.route("/add_products")
#def add_products():
#    products = [
#        Product(name="Macacão menino", description="Macacão para bebé", price=30.00, image="images/macacao.jpg"),
#        Product(name="Body menino/menina", description="Body para recém nascido, menino ou menina", price=20.00, image="images/body.jpg")
#    ]
#    db.session.add_all(products)
#    db.session.commit()
#    return "Products added!"


if __name__ == "__main__":
    app.run(debug=True)