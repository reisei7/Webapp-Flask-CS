from datetime import datetime, timezone
import uuid
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from extensions import db
from models import CartItem, User
from password_policy import hash_password, validate_password_nist, verify_password
from permissions import get_current_user, normalize_role

auth_bp = Blueprint("auth", __name__)

DUMMY_PASSWORD_HASH = hash_password("nieistniejace-haslo-testowe-999")

def get_cart_session_id():
  if "cart_sid" not in session:
    session["cart_sid"] = uuid.uuid4().hex
  return session["cart_sid"]


def get_cart_count(sid):
  items = CartItem.query.filter_by(session_id=sid).all()
  return sum(item.quantity for item in items)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
  sid = get_cart_session_id()
  current_user = get_current_user()

  if request.method == "POST":
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    if len(username) < 3:
      flash("Login musi mieć co najmniej 3 znaki.")
      return redirect(url_for("auth.register"))

    policy_error = validate_password_nist(password, username=username)
    if policy_error:
      flash(policy_error)
      return redirect(url_for("auth.register"))

    if password != confirm:
      flash("Hasła nie są identyczne.")
      return redirect(url_for("auth.register"))

    if User.query.filter_by(username=username).first():
      flash("Nie udało się utworzyć konta. Sprawdź dane i spróbuj ponownie.")
      return redirect(url_for("auth.register"))

    new_user = User(
        username=username,
        password_hash=hash_password(password),
        role="klient",
    )
    db.session.add(new_user)
    db.session.commit()

    session.clear()
    session.permanent = True
    session["user_id"] = new_user.id
    session["logged_in_user"] = new_user.username
    session["user_role"] = new_user.role
    session["last_activity"] = datetime.now(timezone.utc).isoformat()
    flash(f"Konto '{username}' zostało utworzone z domyślną rolą: klient.")
    return redirect(url_for("shop.index"))

  return render_template(
      "register.html",
      page_title="Załóż konto – TechStore",
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
  sid = get_cart_session_id()
  current_user = get_current_user()

  if request.method == "POST":
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    user = User.query.filter_by(username=username).first()
    target_hash = user.password_hash if user else DUMMY_PASSWORD_HASH
    password_ok = verify_password(target_hash, password)

    if user and password_ok:
      normalized_role = normalize_role(user.role)
      if user.role != normalized_role:
        user.role = normalized_role
        db.session.commit()

      session.clear()
      session.permanent = True
      session["user_id"] = user.id
      session["logged_in_user"] = user.username
      session["user_role"] = user.role
      session["last_activity"] = datetime.now(timezone.utc).isoformat()
      flash(f"Zalogowano jako {user.username} ({user.role}).")
      return redirect(url_for("shop.index"))

    flash("Nieprawidłowy login lub hasło.")
    return redirect(url_for("auth.login"))

  return render_template(
      "login.html",
      page_title="Logowanie – TechStore",
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@auth_bp.post("/logout")
def logout():
  session.clear()
  flash("Wylogowano — sesja została zakończona.")
  return redirect(url_for("shop.index"))