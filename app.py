import uuid
from flask import flash, Flask, redirect, render_template, request, session, url_for
from models import CartItem, Product, db, seed_database

app = Flask(__name__)
app.secret_key = "dev-test-secret-key-zmien-na-produkcji"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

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