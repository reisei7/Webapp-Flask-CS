import uuid
from flask import flash, Flask, redirect, render_template, request, session, url_for
from models import CartItem, Product, db, seed_database
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "dev-test-secret-key-zmien-na-produkcji"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
TEST_USER = {
    "username": "admin",
    "password_hash": generate_password_hash("test1234"),
}

db.init_app(app)

with app.app_context():
  seed_database()


def get_cart_session_id():
  if "cart_sid" not in session:
    session["cart_sid"] = uuid.uuid4().hex
  return session["cart_sid"]


def get_cart_count(sid):
  items = CartItem.query.filter_by(session_id=sid).all()
  return sum(item.quantity for item in items)

def admin_required(view_func):
  @wraps(view_func)
  def wrapper(*args, **kwargs):
    if session.get("logged_in_user") != "admin":
      flash("Dostęp tylko dla zalogowanego administratora.")
      return redirect(url_for("login"))
    return view_func(*args, **kwargs)

  return wrapper

@app.route("/login", methods=["GET", "POST"])
def login():
  sid = get_cart_session_id()
  if request.method == "POST":
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if username == TEST_USER["username"] and check_password_hash(
        TEST_USER["password_hash"], password
    ):
      session["logged_in_user"] = username
      flash(f"Zalogowano jako {username}.")
      return redirect(url_for("index"))

    flash("Nieprawidłowy login lub hasło.")
    return redirect(url_for("login"))

  return render_template(
      "login.html",
      page_title="Logowanie – TechTest Store",
      cart_count=get_cart_count(sid),
      current_user=session.get("logged_in_user"),
  )


@app.post("/logout")
def logout():
  session.pop("logged_in_user", None)
  flash("Wylogowano.")
  return redirect(url_for("index"))

@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin_panel():
  sid = get_cart_session_id()
  manage_open = request.args.get("manage") == "1"

  if request.method == "POST":
    action = request.form.get("action")
    manage_open = True

    if action == "update_stock":
      product_id = request.form.get("product_id", type=int)
      new_stock = request.form.get("stock", type=int)
      product = db.session.get(Product, product_id)
      if product and new_stock is not None and new_stock >= 0:
        product.stock = new_stock
        db.session.commit()
        flash(f"Zaktualizowano stan dla: {product.name} ({new_stock} szt.).")
      else:
        flash("Niepoprawna wartość stanu magazynowego.")

    elif action == "add_product":
      name = request.form.get("name", "").strip()
      category = request.form.get("category", "").strip() or "Other"
      price = request.form.get("price", type=float)
      stock = request.form.get("stock", type=int, default=1)
      specs = request.form.get("specs", "").strip() or "Produkt testowy"

      if name and price is not None and price > 0 and stock is not None and stock >= 0:
        new_product = Product(
            name=name,
            category=category,
            price=price,
            stock=stock,
            specs=specs,
        )
        db.session.add(new_product)
        db.session.commit()
        flash(f"Dodano nowy produkt: {name}.")
      else:
        flash("Uzupełnij poprawnie nazwę, cenę i stan produktu.")

    return redirect(url_for("admin_panel", manage=1))

  products = Product.query.order_by(Product.id).all()
  return render_template(
      "admin.html",
      page_title="Panel admina – TechTest Store",
      products=products,
      manage_open=manage_open,
      cart_count=get_cart_count(sid),
  )

@app.route("/")
def index():
  sid = get_cart_session_id()
  selected_category = request.args.get("category", "ALL")

  if selected_category == "ALL":
    products = Product.query.all()
  else:
    products = Product.query.filter_by(category=selected_category).all()

  categories = sorted({p.category for p in Product.query.all()})

  return render_template(
      "index.html",
      page_title="TechStore – Sprzęt komputerowy",
      products=products,
      categories=categories,
      selected_category=selected_category,
      cart_count=get_cart_count(sid),
  )


@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
  sid = get_cart_session_id()
  product = db.session.get(Product, product_id)

  if product and product.stock > 0:
    cart_item = CartItem.query.filter_by(
        session_id=sid, product_id=product_id
    ).first()
    if cart_item:
      if cart_item.quantity < product.stock:
        cart_item.quantity += 1
    else:
      cart_item = CartItem(
          session_id=sid, product_id=product_id, quantity=1
      )
      db.session.add(cart_item)
    db.session.commit()

  return redirect(request.referrer or url_for("index"))


@app.route("/cart")
def view_cart():
  sid = get_cart_session_id()
  db_items = CartItem.query.filter_by(session_id=sid).all()

  cart_items = []
  total_price = 0.0
  for item in db_items:
    subtotal = item.product.price * item.quantity
    total_price += subtotal
    cart_items.append({
        "id": item.id,
        "product": item.product,
        "qty": item.quantity,
        "subtotal": subtotal,
    })

  return render_template(
      "cart.html",
      page_title="Koszyk – TechStore",
      cart_items=cart_items,
      total_price=total_price,
      cart_count=get_cart_count(sid),
  )


@app.post("/cart/remove/<int:item_id>")
def remove_from_cart(item_id):
  sid = get_cart_session_id()
  cart_item = CartItem.query.filter_by(id=item_id, session_id=sid).first()
  if cart_item:
    db.session.delete(cart_item)
    db.session.commit()
  return redirect(url_for("view_cart"))

@app.post("/cart/checkout")
def checkout():
  sid = get_cart_session_id()
  db_items = CartItem.query.filter_by(session_id=sid).all()

  if not db_items:
    flash("Koszyk jest pusty.")
    return redirect(url_for("view_cart"))

  for item in db_items:
    if item.quantity > item.product.stock:
      flash(
          f"Za mało sztuk na stanie dla: {item.product.name} "
          f"(dostępne: {item.product.stock})."
      )
      return redirect(url_for("view_cart"))

  for item in db_items:
    item.product.stock -= item.quantity
    db.session.delete(item)

  db.session.commit()
  flash("Zakup zrealizowany — stan magazynowy został zaktualizowany.")
  return redirect(url_for("view_cart"))


@app.post("/cart/clear")
def clear_cart():
  sid = get_cart_session_id()
  CartItem.query.filter_by(session_id=sid).delete()
  db.session.commit()
  return redirect(url_for("view_cart"))


if __name__ == "__main__":
  app.run(debug=True)