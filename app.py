from functools import wraps
import uuid
from flask import flash, Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from models import CartItem, Product, User, VALID_ROLES, db, seed_database

app = Flask(__name__)
app.secret_key = "dev-test-secret-key-zmien-na-produkcji"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

with app.app_context():
  seed_database()


def normalize_role(role):
  if not role:
    return "Gość"
  mapping = {
      "administrator": "Administrator",
      "admin": "Administrator",
      "kierownik": "Kierownik",
      "pracownik": "Pracownik",
      "klient": "klient",
      "gość": "Gość",
      "gosc": "Gość",
  }
  return mapping.get(role.strip().lower(), role.strip())


def get_cart_session_id():
  if "cart_sid" not in session:
    session["cart_sid"] = uuid.uuid4().hex
  return session["cart_sid"]


def get_cart_count(sid):
  items = CartItem.query.filter_by(session_id=sid).all()
  return sum(item.quantity for item in items)


def get_current_user():
  user = None
  user_id = session.get("user_id")
  if user_id:
    user = db.session.get(User, user_id)

  if not user and session.get("logged_in_user"):
    user = User.query.filter_by(username=session["logged_in_user"]).first()
    if user:
      session["user_id"] = user.id

  if user:
    normalized = normalize_role(user.role)
    if user.role != normalized:
      user.role = normalized
      db.session.commit()
    session["logged_in_user"] = user.username
    session["user_role"] = user.role

  return user


def can_access_admin(user):
  return bool(
      user
      and normalize_role(user.role)
      in {"Administrator", "Kierownik", "Pracownik"}
  )


def can_manage_permissions(user):
  return bool(user and normalize_role(user.role) in {"Administrator", "Kierownik"})


def can_add_products(user):
  return bool(
      user
      and normalize_role(user.role)
      in {"Administrator", "Kierownik", "Pracownik"}
  )


def staff_required(view_func):
  @wraps(view_func)
  def wrapper(*args, **kwargs):
    user = get_current_user()
    if not can_access_admin(user):
      flash("Brak uprawnień do panelu pracowniczego/administracyjnego.")
      return redirect(url_for("login"))
    return view_func(*args, **kwargs)

  return wrapper


@app.route("/")
def index():
  sid = get_cart_session_id()
  selected_category = request.args.get("category", "ALL")
  search_query = request.args.get("q", "").strip()

  query = Product.query
  if selected_category != "ALL":
    query = query.filter_by(category=selected_category)
  if search_query:
    like_pattern = f"%{search_query}%"
    query = query.filter(
        db.or_(
            Product.name.ilike(like_pattern),
            Product.specs.ilike(like_pattern),
            Product.category.ilike(like_pattern),
        )
    )

  products = query.order_by(Product.id).all()
  categories = sorted({p.category for p in Product.query.all()})
  current_user = get_current_user()

  return render_template(
      "index.html",
      page_title="TechStore – Sprzęt komputerowy",
      products=products,
      categories=categories,
      selected_category=selected_category,
      search_query=search_query,
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@app.route("/register", methods=["GET", "POST"])
def register():
  sid = get_cart_session_id()
  current_user = get_current_user()

  if request.method == "POST":
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    if len(username) < 3:
      flash("Login musi mieć co najmniej 3 znaki.")
      return redirect(url_for("register"))
    if len(password) < 4:
      flash("Hasło musi mieć co najmniej 4 znaki.")
      return redirect(url_for("register"))
    if password != confirm:
      flash("Hasła nie są identyczne.")
      return redirect(url_for("register"))
    if User.query.filter_by(username=username).first():
      flash("Taki login już istnieje.")
      return redirect(url_for("register"))

    new_user = User(
        username=username,
        password_hash=generate_password_hash(password),
        role="klient",
    )
    db.session.add(new_user)
    db.session.commit()

    session["user_id"] = new_user.id
    session["logged_in_user"] = new_user.username
    session["user_role"] = new_user.role
    flash(f"Konto '{username}' zostało utworzone z domyślną rolą: klient.")
    return redirect(url_for("index"))

  return render_template(
      "register.html",
      page_title="Załóż konto – TechStore",
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@app.route("/login", methods=["GET", "POST"])
def login():
  sid = get_cart_session_id()
  current_user = get_current_user()

  if request.method == "POST":
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password_hash, password):
      normalized_role = normalize_role(user.role)
      if user.role != normalized_role:
        user.role = normalized_role
        db.session.commit()

      session["user_id"] = user.id
      session["logged_in_user"] = user.username
      session["user_role"] = user.role
      flash(f"Zalogowano jako {user.username} ({user.role}).")
      return redirect(url_for("index"))

    flash("Nieprawidłowy login lub hasło.")
    return redirect(url_for("login"))

  return render_template(
      "login.html",
      page_title="Logowanie – TechStore",
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@app.post("/logout")
def logout():
  session.pop("user_id", None)
  session.pop("logged_in_user", None)
  session.pop("user_role", None)
  flash("Wylogowano.")
  return redirect(url_for("index"))


@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
  sid = get_cart_session_id()
  product = db.session.get(Product, product_id)

  if not product or product.stock <= 0:
    flash("Ten produkt jest obecnie niedostępny na stanie.")
    return redirect(request.referrer or url_for("index"))

  cart_item = CartItem.query.filter_by(
      session_id=sid, product_id=product_id
  ).first()
  current_qty = cart_item.quantity if cart_item else 0

  if current_qty + 1 > product.stock:
    flash(f"Nie możesz dodać więcej niż wynosi stan ({product.stock} szt.).")
    return redirect(request.referrer or url_for("index"))

  if cart_item:
    cart_item.quantity += 1
  else:
    db.session.add(CartItem(session_id=sid, product_id=product_id, quantity=1))

  db.session.commit()
  flash(f"Dodano do koszyka: {product.name}.")
  return redirect(request.referrer or url_for("index"))


@app.route("/cart")
def view_cart():
  sid = get_cart_session_id()
  db_items = CartItem.query.filter_by(session_id=sid).all()
  current_user = get_current_user()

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
      current_user=current_user,
  )


@app.post("/cart/remove/<int:item_id>")
def remove_from_cart(item_id):
  sid = get_cart_session_id()
  cart_item = CartItem.query.filter_by(id=item_id, session_id=sid).first()
  if cart_item:
    db.session.delete(cart_item)
    db.session.commit()
  return redirect(url_for("view_cart"))


@app.post("/cart/clear")
def clear_cart():
  sid = get_cart_session_id()
  CartItem.query.filter_by(session_id=sid).delete()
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
    item.product.stock = max(0, item.product.stock - item.quantity)
    db.session.delete(item)

  db.session.commit()
  flash("Kupiono! Stan magazynowy został pomniejszony.")
  return redirect(url_for("index"))


@app.route("/admin", methods=["GET", "POST"])
@staff_required
def admin_panel():
  sid = get_cart_session_id()
  current_user = get_current_user()
  active_tab = request.args.get("tab", "produkty")
  manage_open = request.args.get("manage") == "1"

  if request.method == "POST":
    action = request.form.get("action")

    if action == "add_product":
      if not can_add_products(current_user):
        flash("Brak uprawnień do dodawania produktów.")
        return redirect(url_for("admin_panel", tab="produkty"))

      name = request.form.get("name", "").strip()
      category = request.form.get("category", "").strip() or "Other"
      price = request.form.get("price", type=float)
      stock = request.form.get("stock", type=int, default=1)
      specs = request.form.get("specs", "").strip() or "Produkt testowy"

      if (
          name
          and price is not None
          and price > 0
          and stock is not None
          and stock >= 0
      ):
        db.session.add(
            Product(
                name=name,
                category=category,
                price=price,
                stock=stock,
                specs=specs,
            )
        )
        db.session.commit()
        flash(f"Dodano produkt: {name}.")
      else:
        flash("Podaj poprawne dane produktu.")
      return redirect(url_for("admin_panel", tab="produkty", manage=1))

    if action == "update_stock":
      if not can_add_products(current_user):
        flash("Brak uprawnień do zmiany stanu magazynowego.")
        return redirect(url_for("admin_panel", tab="produkty"))

      product_id = request.form.get("product_id", type=int)
      new_stock = request.form.get("stock", type=int)
      product = db.session.get(Product, product_id)
      if product and new_stock is not None and new_stock >= 0:
        product.stock = new_stock
        db.session.commit()
        flash(f"Zaktualizowano stan dla: {product.name}.")
      else:
        flash("Niepoprawna wartość stanu.")
      return redirect(url_for("admin_panel", tab="produkty", manage=1))

    if action == "assign_role":
      if not can_manage_permissions(current_user):
        flash("Pracownik nie ma uprawnień do nadawania ról.")
        return redirect(url_for("admin_panel", tab="produkty"))

      target_id = request.form.get("user_id", type=int)
      new_role = normalize_role(request.form.get("role", ""))
      target_user = db.session.get(User, target_id)

      if not target_user or new_role not in VALID_ROLES:
        flash("Niepoprawny użytkownik lub rola.")
        return redirect(url_for("admin_panel", tab="uprawnienia"))

      actor_role = normalize_role(current_user.role)
      target_current_role = normalize_role(target_user.role)

      if actor_role == "Administrator":
        target_user.role = new_role
        db.session.commit()
        flash(
            f"Nadano rolę '{new_role}' użytkownikowi {target_user.username}."
        )
      elif actor_role == "Kierownik":
        if target_current_role == "Administrator":
          flash("Kierownik nie może zmieniać roli Administratora.")
        elif new_role not in {"Pracownik", "klient", "Gość"}:
          flash(
              "Kierownik może nadawać wyłącznie rolę Pracownik (lub ustawić"
              " klient / Gość)."
          )
        else:
          target_user.role = new_role
          db.session.commit()
          flash(
              f"Zaktualizowano rolę użytkownika {target_user.username} na"
              f" '{new_role}'."
          )

      return redirect(url_for("admin_panel", tab="uprawnienia"))

  products = Product.query.order_by(Product.id).all()
  users = User.query.order_by(User.id).all()

  actor_role = normalize_role(current_user.role)
  if actor_role == "Kierownik":
    allowed_roles_for_assign = ["Gość", "klient", "Pracownik"]
  elif actor_role == "Administrator":
    allowed_roles_for_assign = VALID_ROLES
  else:
    allowed_roles_for_assign = []

  return render_template(
      "admin.html",
      page_title="Panel – TechStore",
      products=products,
      users=users,
      current_user=current_user,
      active_tab=active_tab,
      manage_open=manage_open,
      can_manage_permissions=can_manage_permissions(current_user),
      allowed_roles_for_assign=allowed_roles_for_assign,
      cart_count=get_cart_count(sid),
  )


if __name__ == "__main__":
  app.run(debug=True)