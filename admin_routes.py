from flask import Blueprint, flash, redirect, render_template, request, url_for
from auth_routes import get_cart_count, get_cart_session_id
from extensions import db
from models import Product, User, VALID_ROLES
from permissions import can_add_products, can_manage_permissions, get_current_user, normalize_role, staff_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin", methods=["GET", "POST"])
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
        return redirect(url_for("admin.admin_panel", tab="produkty"))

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
      return redirect(url_for("admin.admin_panel", tab="produkty", manage=1))

    if action == "update_stock":
      if not can_add_products(current_user):
        flash("Brak uprawnień do zmiany stanu magazynowego.")
        return redirect(url_for("admin.admin_panel", tab="produkty"))

      product_id = request.form.get("product_id", type=int)
      new_stock = request.form.get("stock", type=int)
      product = db.session.get(Product, product_id)
      if product and new_stock is not None and new_stock >= 0:
        product.stock = new_stock
        db.session.commit()
        flash(f"Zaktualizowano stan dla: {product.name}.")
      else:
        flash("Niepoprawna wartość stanu.")
      return redirect(url_for("admin.admin_panel", tab="produkty", manage=1))

    if action == "assign_role":
      if not can_manage_permissions(current_user):
        flash("Pracownik nie ma uprawnień do nadawania ról.")
        return redirect(url_for("admin.admin_panel", tab="produkty"))

      target_id = request.form.get("user_id", type=int)
      new_role = normalize_role(request.form.get("role", ""))
      target_user = db.session.get(User, target_id)

      if not target_user or new_role not in VALID_ROLES:
        flash("Niepoprawny użytkownik lub rola.")
        return redirect(url_for("admin.admin_panel", tab="uprawnienia"))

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

      return redirect(url_for("admin.admin_panel", tab="uprawnienia"))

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