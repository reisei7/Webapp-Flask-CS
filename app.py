from flask import Flask
from admin_routes import admin_bp
from auth_routes import auth_bp
from extensions import db
from models import seed_database
from shop_routes import shop_bp


def create_app():
  app = Flask(__name__)
  app.secret_key = "dev-test-secret-key-zmien-na-produkcji"
  app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
  app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

  db.init_app(app)

  with app.app_context():
    seed_database()

  app.register_blueprint(auth_bp)
  app.register_blueprint(shop_bp)
  app.register_blueprint(admin_bp)

  return app


app = create_app()

if __name__ == "__main__":
  app.run(debug=True)