from functools import wraps
from flask import flash, redirect, session, url_for
from extensions import db
from models import User

STAFF_ROLES = {"Administrator", "Kierownik", "Pracownik"}
PERMISSION_MANAGERS = {"Administrator", "Kierownik"}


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
  return bool(user and normalize_role(user.role) in STAFF_ROLES)


def can_manage_permissions(user):
  return bool(user and normalize_role(user.role) in PERMISSION_MANAGERS)


def can_add_products(user):
  return bool(user and normalize_role(user.role) in STAFF_ROLES)


def staff_required(view_func):
  @wraps(view_func)
  def wrapper(*args, **kwargs):
    user = get_current_user()
    if not can_access_admin(user):
      flash("Brak uprawnień do panelu pracowniczego/administracyjnego.")
      return redirect(url_for("auth.login"))
    return view_func(*args, **kwargs)

  return wrapper