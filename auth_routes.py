from datetime import datetime, timezone
import uuid
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from extensions import db
from models import CartItem, get_or_create_settings, PasswordHistory, User
from password_policy import hash_password, validate_new_password, verify_password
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
  settings = get_or_create_settings()

  if request.method == "POST":
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    if len(username) < 3:
      flash("Login musi mieć co najmniej 3 znaki.")
      return redirect(url_for("auth.register"))

    policy_error = validate_new_password(
        password,
        username=username,
        enforce_policy=settings.enforce_password_policy,
        forbid_user_data=getattr(settings, "forbid_user_data_in_password", True),
    )
    if policy_error:
      flash(policy_error)
      return redirect(url_for("auth.register"))

    if password != confirm:
      flash("Hasła nie są identyczne.")
      return redirect(url_for("auth.register"))

    if User.query.filter_by(username=username).first():
      flash("Nie udało się utworzyć konta. Sprawdź dane.")
      return redirect(url_for("auth.register"))

    pw_hash = hash_password(password)
    now = datetime.now(timezone.utc)
    new_user = User(
        username=username,
        password_hash=pw_hash,
        role="Gość",
        is_active=True,
        must_change_password=False,
        is_temp_password=False,
        password_changed_at=now,
    )
    db.session.add(new_user)
    db.session.flush()
    db.session.add(PasswordHistory(user_id=new_user.id, password_hash=pw_hash))
    db.session.commit()

    session.clear()
    session.permanent = True
    session["user_id"] = new_user.id
    session["logged_in_user"] = new_user.username
    session["user_role"] = new_user.role
    session["last_activity"] = now.isoformat()
    flash(f"Konto '{username}' zostało utworzone (rola: Gość).")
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

    if not user or not password_ok or not user.is_active:
      flash("Login lub hasło niepoprawne")
      return redirect(url_for("auth.login"))

    now = datetime.now(timezone.utc)

    if user.is_temp_password and user.temp_password_expires_at:
      exp = user.temp_password_expires_at
      if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
      if now > exp:
        flash("Hasło jednorazowe wygasło. Skontaktuj się z administratorem.")
        return redirect(url_for("auth.login"))

    normalized_role = normalize_role(user.role)
    if user.role != normalized_role:
      user.role = normalized_role
      db.session.commit()

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["logged_in_user"] = user.username
    session["user_role"] = user.role
    session["last_activity"] = now.isoformat()

    settings = get_or_create_settings()
    if user.must_change_password:
      flash("Wymagana zmiana hasła. Podaj nowe hasło dwukrotnie.")
      return redirect(url_for("auth.change_password"))

    if user.password_changed_at:
      changed = user.password_changed_at
      if changed.tzinfo is None:
        changed = changed.replace(tzinfo=timezone.utc)
      if (now - changed).days >= max(1, settings.password_max_age_days):
        user.must_change_password = True
        db.session.commit()
        flash("Upłynął termin ważności hasła. Ustaw nowe hasło.")
        return redirect(url_for("auth.change_password"))

    flash(f"Zalogowano jako {user.username} ({user.role}).")
    return redirect(url_for("shop.index"))

  return render_template(
      "login.html",
      page_title="Logowanie – TechStore",
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@auth_bp.route("/change-password", methods=["GET", "POST"])
def change_password():
  sid = get_cart_session_id()
  current_user = get_current_user()
  if not current_user:
    flash("Zaloguj się, aby zmienić hasło.")
    return redirect(url_for("auth.login"))

  settings = get_or_create_settings()

  if request.method == "POST":
    old_password = request.form.get("old_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not verify_password(current_user.password_hash, old_password):
      flash("Obecne hasło jest niepoprawne.")
      return redirect(url_for("auth.change_password"))

    if new_password != confirm_password:
      flash("Nowe hasła nie są identyczne.")
      return redirect(url_for("auth.change_password"))

    history_limit = max(1, settings.password_history_limit)
    hist_entries = (
        PasswordHistory.query.filter_by(user_id=current_user.id)
        .order_by(PasswordHistory.created_at.desc(), PasswordHistory.id.desc())
        .limit(history_limit)
        .all()
    )
    prev_hashes = [h.password_hash for h in hist_entries]
    if current_user.password_hash not in prev_hashes:
      prev_hashes.insert(0, current_user.password_hash)

    err = validate_new_password(
        new_password,
        username=current_user.username,
        enforce_policy=settings.enforce_password_policy,
        forbid_user_data=getattr(settings, "forbid_user_data_in_password", True),
        previous_hashes=prev_hashes,
    )
    if err:
      flash(err)
      return redirect(url_for("auth.change_password"))

    now = datetime.now(timezone.utc)
    new_hash = hash_password(new_password)
    current_user.password_hash = new_hash
    current_user.must_change_password = False
    current_user.is_temp_password = False
    current_user.temp_password_expires_at = None
    current_user.password_changed_at = now

    db.session.add(
        PasswordHistory(
            user_id=current_user.id, password_hash=new_hash, created_at=now
        )
    )
    db.session.flush()

    all_hist = (
        PasswordHistory.query.filter_by(user_id=current_user.id)
        .order_by(PasswordHistory.created_at.desc(), PasswordHistory.id.desc())
        .all()
    )
    for extra in all_hist[history_limit:]:
      db.session.delete(extra)

    db.session.commit()

    flash("Hasło zostało pomyślnie zmienione.")
    return redirect(url_for("shop.index"))

  return render_template(
      "change_password.html",
      page_title="Zmiana hasła – TechStore",
      cart_count=get_cart_count(sid),
      current_user=current_user,
  )


@auth_bp.post("/logout")
def logout():
  session.clear()
  flash("Wylogowano — sesja została zakończona.")
  return redirect(url_for("shop.index"))