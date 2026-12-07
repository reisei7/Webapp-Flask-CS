from functools import wraps
from flask import flash, redirect, render_template, request, session, url_for
from extensions import db
from models import User

STAFF_ROLES = {"Administrator", "Kierownik", "Pracownik"}
PERMISSION_MANAGERS = {"Administrator", "Kierownik"}


def normalize_role(role: str | None) -> str:
  if not role:
    return "Gość"
  mapping = {
      "administrator": "Administrator",
      "admin": "Administrator",
      "kierownik": "Kierownik",
      "pracownik": "Pracownik",
      "gość": "Gość",
      "gosc": "Gość",
  }
  return mapping.get(role.strip().lower(), role.strip())


def get_current_user() -> User | None:
  user = None
  user_id = session.get("user_id")
  if user_id:
    user = db.session.get(User, user_id)

  if not user and session.get("logged_in_user"):
    user = User.query.filter_by(username=session["logged_in_user"]).first()
    if user:
      session["user_id"] = user.id

  if user:
    if not user.is_active:
      session.clear()
      return None
    normalized = normalize_role(user.role)
    if user.role != normalized:
      user.role = normalized
      db.session.commit()
    session["logged_in_user"] = user.username
    session["user_role"] = user.role

  return user


def can_access_admin(user: User | None) -> bool:
  return bool(user and user.is_active and normalize_role(user.role) in STAFF_ROLES)


def can_manage_permissions(user: User | None) -> bool:
  return bool(
      user and user.is_active and normalize_role(user.role) in PERMISSION_MANAGERS
  )


def can_manage_users_full(user: User | None) -> bool:
  return bool(
      user and user.is_active and normalize_role(user.role) == "Administrator"
  )


def can_add_products(user: User | None) -> bool:
  return bool(user and user.is_active and normalize_role(user.role) in STAFF_ROLES)


def staff_required(view_func):
  @wraps(view_func)
  def wrapper(*args, **kwargs):
    user = get_current_user()
    if not user:
      flash("Zaloguj się, aby uzyskać dostęp.")
      return redirect(url_for("auth.login"))
    if user.must_change_password and request.endpoint != "auth.change_password":
      flash("Musisz zmienić hasło przed przejściem dalej.")
      return redirect(url_for("auth.change_password"))
    if not can_access_admin(user):
      return render_template("403.html", current_user=user), 403
    return view_func(*args, **kwargs)

  return wrapper