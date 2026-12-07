from datetime import datetime, timedelta, timezone
from flask import Blueprint, flash, redirect, render_template, request, url_for
from extensions import db
from models import get_or_create_settings, PasswordHistory, Product, User, VALID_ROLES
from password_policy import generate_one_time_password, hash_password
from permissions import (
    can_add_products,
    can_manage_permissions,
    can_manage_users_full,
    get_current_user,
    normalize_role,
    staff_required,
)
from shop_routes import get_cart_count, get_cart_session_id

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin", methods=["GET", "POST"])
@staff_required
def admin_panel():
  sid = get_cart_session_id()
  current_user = get_current_user()
  settings = get_or_create_settings()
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
        flash("Brak uprawnień do nadawania ról.")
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
        flash(f"Nadano rolę '{new_role}' użytkownikowi {target_user.username}.")
      elif actor_role == "Kierownik":
        if target_current_role == "Administrator":
          flash("Kierownik nie może zmieniać roli Administratora.")
        elif new_role not in {"Pracownik", "Gość"}:
          flash("Kierownik może nadawać wyłącznie rolę Pracownik lub Gość.")
        else:
          target_user.role = new_role
          db.session.commit()
          flash(f"Zaktualizowano rolę {target_user.username} na '{new_role}'.")

      return redirect(url_for("admin.admin_panel", tab="uprawnienia"))

    # Poniższe akcje wyłącznie dla Administratora
    if not can_manage_users_full(current_user):
      flash("Tylko Administrator może zarządzać użytkownikami i polityką systemu.")
      return redirect(url_for("admin.admin_panel", tab="produkty"))

    if action == "create_user":
      username = request.form.get("username", "").strip()
      role = normalize_role(request.form.get("role", "Gość"))

      if len(username) < 3 or role not in VALID_ROLES:
        flash("Podaj poprawny login (min. 3 znaki) i rolę.")
        return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

      if User.query.filter_by(username=username).first():
        flash("Użytkownik o takim loginie już istnieje.")
        return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

      otp_plain = generate_one_time_password()
      otp_hash = hash_password(otp_plain)
      expires_at = datetime.now(timezone.utc) + timedelta(
          hours=max(1, settings.temp_password_ttl_hours)
      )

      u = User(
          username=username,
          password_hash=otp_hash,
          role=role,
          is_active=True,
          must_change_password=True,
          is_temp_password=True,
          temp_password_expires_at=expires_at,
      )
      db.session.add(u)
      db.session.flush()
      db.session.add(PasswordHistory(user_id=u.id, password_hash=otp_hash))
      db.session.commit()

      flash(
          f"Utworzono konto '{username}'. Hasło jednorazowe: {otp_plain} "
          f"(ważne do {expires_at.strftime('%Y-%m-%d %H:%M UTC')})."
      )
      return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

    if action == "edit_user":
      target_id = request.form.get("user_id", type=int)
      new_username = request.form.get("username", "").strip()
      new_role = normalize_role(request.form.get("role", "Gość"))
      target_user = db.session.get(User, target_id)

      if not target_user or len(new_username) < 3 or new_role not in VALID_ROLES:
        flash("Niepoprawne dane edycji użytkownika.")
        return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

      conflict = User.query.filter(
          User.username == new_username, User.id != target_user.id
      ).first()
      if conflict:
        flash("Ten login jest już zajęty.")
        return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

      target_user.username = new_username
      target_user.role = new_role
      db.session.commit()
      flash(f"Zaktualizowano użytkownika #{target_user.id}.")
      return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

    if action == "toggle_block_user":
      target_id = request.form.get("user_id", type=int)
      target_user = db.session.get(User, target_id)
      if not target_user:
        flash("Nie znaleziono użytkownika.")
      elif target_user.id == current_user.id:
        flash("Nie możesz zablokować własnego konta.")
      else:
        target_user.is_active = not target_user.is_active
        db.session.commit()
        status_txt = "odblokowano" if target_user.is_active else "zablokowano"
        flash(f"Konto '{target_user.username}' zostało {status_txt}.")
      return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

    if action == "reset_password_otp":
      target_id = request.form.get("user_id", type=int)
      target_user = db.session.get(User, target_id)
      if not target_user:
        flash("Nie znaleziono użytkownika.")
        return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

      otp_plain = generate_one_time_password()
      otp_hash = hash_password(otp_plain)
      expires_at = datetime.now(timezone.utc) + timedelta(
          hours=max(1, settings.temp_password_ttl_hours)
      )

      target_user.password_hash = otp_hash
      target_user.must_change_password = True
      target_user.is_temp_password = True
      target_user.temp_password_expires_at = expires_at
      db.session.add(
          PasswordHistory(user_id=target_user.id, password_hash=otp_hash)
      )
      db.session.commit()

      flash(
          f"Nowe hasło jednorazowe dla '{target_user.username}': {otp_plain} "
          f"(ważne do {expires_at.strftime('%Y-%m-%d %H:%M UTC')})."
      )
      return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

    if action == "delete_user":
      target_id = request.form.get("user_id", type=int)
      target_user = db.session.get(User, target_id)
      if not target_user:
        flash("Nie znaleziono użytkownika.")
      elif target_user.id == current_user.id:
        flash("Nie możesz usunąć własnego konta.")
      else:
        uname = target_user.username
        db.session.delete(target_user)
        db.session.commit()
        flash(f"Usunięto użytkownika '{uname}'.")
      return redirect(url_for("admin.admin_panel", tab="uzytkownicy"))

    if action == "update_settings":
      enforce_policy = request.form.get("enforce_password_policy") == "1"
      forbid_user_data = request.form.get("forbid_user_data_in_password") == "1"
      max_age_days = request.form.get("password_max_age_days", type=int, default=90)
      idle_minutes = request.form.get("session_idle_minutes", type=int, default=15)
      history_limit = request.form.get("password_history_limit", type=int, default=5)
      otp_ttl_hours = request.form.get("temp_password_ttl_hours", type=int, default=12)

      settings.enforce_password_policy = enforce_policy
      if hasattr(settings, "forbid_user_data_in_password"):
        settings.forbid_user_data_in_password = forbid_user_data
      settings.password_max_age_days = max(1, min(3650, max_age_days))
      settings.session_idle_minutes = max(1, min(1440, idle_minutes))
      settings.password_history_limit = max(1, min(50, history_limit))
      settings.temp_password_ttl_hours = max(1, min(720, otp_ttl_hours))
      db.session.commit()

      flash("Zapisano ustawienia polityki haseł i sesji.")
      return redirect(url_for("admin.admin_panel", tab="ustawienia"))

  products = Product.query.order_by(Product.id).all()
  users = User.query.order_by(User.id).all()
  actor_role = normalize_role(current_user.role)

  if actor_role == "Kierownik":
    allowed_roles_for_assign = [r for r in ["Gość", "Pracownik"] if r in VALID_ROLES]
  elif actor_role == "Administrator":
    allowed_roles_for_assign = VALID_ROLES
  else:
    allowed_roles_for_assign = []

  return render_template(
      "admin.html",
      page_title="Panel – TechStore",
      products=products,
      users=users,
      valid_roles=VALID_ROLES,
      settings=settings,
      current_user=current_user,
      active_tab=active_tab,
      manage_open=manage_open,
      can_manage_permissions=can_manage_permissions(current_user),
      can_manage_users_full=can_manage_users_full(current_user),
      allowed_roles_for_assign=allowed_roles_for_assign,
      cart_count=get_cart_count(sid),
  )