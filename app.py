from datetime import datetime, timedelta, timezone
from flask import Flask, flash, redirect, request, session, url_for
from admin_routes import admin_bp
from auth_routes import auth_bp
from extensions import db
from models import seed_database
from shop_routes import shop_bp

IDLE_TIMEOUT = timedelta(minutes=15)


def create_app():
  app = Flask(__name__)
  app.secret_key = "dev-test-secret-key-zmien-na-produkcji"
  app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
  app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
  app.config["PERMANENT_SESSION_LIFETIME"] = IDLE_TIMEOUT
  app.config["SESSION_COOKIE_HTTPONLY"] = True
  app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

  db.init_app(app)

  with app.app_context():
    seed_database()

  @app.before_request
  def enforce_session_idle_timeout():
    if "user_id" not in session and "logged_in_user" not in session:
      return None

    now = datetime.now(timezone.utc)
    last_seen_raw = session.get("last_activity")

    if last_seen_raw:
      try:
        last_seen = datetime.fromisoformat(last_seen_raw)
        if last_seen.tzinfo is None:
          last_seen = last_seen.replace(tzinfo=timezone.utc)
        if now - last_seen > IDLE_TIMEOUT:
          session.clear()
          flash("Sesja wygasła z powodu bezczynności. Zaloguj się ponownie.")
          if request.endpoint not in {"auth.login", "auth.register", "static"}:
            return redirect(url_for("auth.login"))
          return None
      except ValueError:
        session.clear()
        return redirect(url_for("auth.login"))

    session.permanent = True
    session["last_activity"] = now.isoformat()
    return None

  app.register_blueprint(auth_bp)
  app.register_blueprint(shop_bp)
  app.register_blueprint(admin_bp)

  return app


app = create_app()

if __name__ == "__main__":
  app.run(debug=True)