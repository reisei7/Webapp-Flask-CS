from datetime import datetime, timedelta, timezone
from flask import Flask, flash, redirect, request, session, url_for
from admin_routes import admin_bp
from auth_routes import auth_bp
from extensions import db
from models import get_or_create_settings, seed_database
from permissions import get_current_user
from shop_routes import shop_bp


def create_app():
  app = Flask(__name__)
  app.secret_key = "dev-test-secret-key-zmien-na-produkcji"
  app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
  app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
  app.config["SESSION_COOKIE_HTTPONLY"] = True
  app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

  db.init_app(app)

  with app.app_context():
    seed_database()

  @app.before_request
  def enforce_session_and_password_state():
    if request.endpoint == "static":
      return None

    settings = get_or_create_settings()
    idle_delta = timedelta(minutes=max(1, settings.session_idle_minutes))
    app.config["PERMANENT_SESSION_LIFETIME"] = idle_delta

    if "user_id" not in session and "pending_2fa_user_id" not in session:
      return None

    now = datetime.now(timezone.utc)
    last_seen_raw = session.get("last_activity")

    if last_seen_raw:
      try:
        last_seen = datetime.fromisoformat(last_seen_raw)
        if last_seen.tzinfo is None:
          last_seen = last_seen.replace(tzinfo=timezone.utc)
        if now - last_seen > idle_delta:
          session.clear()
          flash("Sesja wygasła z powodu bezczynności.")
          if request.endpoint not in {"auth.login", "auth.register"}:
            return redirect(url_for("auth.login"))
          return None
      except ValueError:
        session.clear()
        flash("Sesja wygasła. Zaloguj się ponownie.")
        if request.endpoint not in {"auth.login", "auth.register"}:
          return redirect(url_for("auth.login"))
        return None

    user = get_current_user()
    if user and not user.is_active:
      session.clear()
      flash("Konto zostało zablokowane.")
      return redirect(url_for("auth.login"))

    session.permanent = True
    session["last_activity"] = now.isoformat()

    if user and user.must_change_password:
      allowed_endpoints = {"auth.change_password", "auth.logout"}
      if request.endpoint not in allowed_endpoints:
        flash("Wymagana zmiana hasła przy pierwszym logowaniu / po resecie.")
        return redirect(url_for("auth.change_password"))

    return None

  app.register_blueprint(auth_bp)
  app.register_blueprint(shop_bp)
  app.register_blueprint(admin_bp)

  return app


app = create_app()

if __name__ == "__main__":
  app.run(debug=True)