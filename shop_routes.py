from flask import Blueprint, flash, redirect, render_template, request, url_for
from auth_routes import get_cart_count, get_cart_session_id
from extensions import db
from models import CartItem, Product
from permissions import get_current_user

shop_bp = Blueprint("shop", __name__)


@shop_bp.route("/")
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


@shop_bp.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
  sid = get_cart_session_id()
  product = db.session.get(Product, product_id)

  if not product or product.stock <= 0:
    flash("Ten produkt jest obecnie niedostępny na stanie.")
    return redirect(request.referrer or url_for("shop.index"))

  cart_item = CartItem.query.filter_by(
      session_id=sid, product_id=product_id
  ).first()
  current_qty = cart_item.quantity if cart_item else 0

  if current_qty + 1 > product.stock:
    flash(f"Nie możesz dodać więcej niż wynosi stan ({product.stock} szt.).")
    return redirect(request.referrer or url_for("shop.index"))

  if cart_item:
    cart_item.quantity += 1
  else:
    db.session.add(CartItem(session_id=sid, product_id=product_id, quantity=1))

  db.session.commit()
  flash(f"Dodano do koszyka: {product.name}.")
  return redirect(request.referrer or url_for("shop.index"))


@shop_bp.route("/cart")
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


@shop_bp.post("/cart/remove/<int:item_id>")
def remove_from_cart(item_id):
  sid = get_cart_session_id()
  cart_item = CartItem.query.filter_by(id=item_id, session_id=sid).first()
  if cart_item:
    db.session.delete(cart_item)
    db.session.commit()
  return redirect(url_for("shop.view_cart"))


@shop_bp.post("/cart/clear")
def clear_cart():
  sid = get_cart_session_id()
  CartItem.query.filter_by(session_id=sid).delete()
  db.session.commit()
  return redirect(url_for("shop.view_cart"))


@shop_bp.post("/cart/checkout")
def checkout():
  sid = get_cart_session_id()
  db_items = CartItem.query.filter_by(session_id=sid).all()

  if not db_items:
    flash("Koszyk jest pusty.")
    return redirect(url_for("shop.view_cart"))

  for item in db_items:
    if item.quantity > item.product.stock:
      flash(
          f"Za mało sztuk na stanie dla: {item.product.name} "
          f"(dostępne: {item.product.stock})."
      )
      return redirect(url_for("shop.view_cart"))

  for item in db_items:
    item.product.stock = max(0, item.product.stock - item.quantity)
    db.session.delete(item)

  db.session.commit()
  flash("Kupiono! Stan magazynowy został pomniejszony.")
  return redirect(url_for("shop.index"))