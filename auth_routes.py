import uuid
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from extensions import db
from models import CartItem, User
from permissions import get_current_user, normalize_role

auth_bp = Blueprint("auth", __name__)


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
    if len(password) < 4:
      flash("Hasło musi mieć co najmniej 4 znaki.")
      return redirect(url_for("auth.register"))
    if password != confirm:
      flash("Hasła nie są identyczne.")
      return redirect(url_for("auth.register"))
    if User.query.filter_by(username=username).first():
      flash("Taki login już istnieje.")
      return redirect(url_for("auth.register"))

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
    if user and check_password_hash(user.password_hash, password):
      normalized_role = normalize_role(user.role)
      if user.role != normalized_role:
        user.role = normalized_role
        db.session.commit()

      session["user_id"] = user.id
      session["logged_in_user"] = user.username
      session["user_role"] = user.role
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
  session.pop("user_id", None)
  session.pop("logged_in_user", None)
  session.pop("user_role", None)
  flash("Wylogowano.")
  return redirect(url_for("shop.index"))