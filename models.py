from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash
from seed_data import INITIAL_PRODUCTS

db = SQLAlchemy()

VALID_ROLES = ["Gość", "klient", "Pracownik", "Kierownik", "Administrator"]


class Product(db.Model):
  __tablename__ = "products"

  id = db.Column(db.Integer, primary_key=True)
  name = db.Column(db.String(120), nullable=False)
  category = db.Column(db.String(50), nullable=False)
  price = db.Column(db.Float, nullable=False)
  stock = db.Column(db.Integer, nullable=False, default=0)
  specs = db.Column(db.String(255), nullable=False)


class CartItem(db.Model):
  __tablename__ = "cart_items"

  id = db.Column(db.Integer, primary_key=True)
  session_id = db.Column(db.String(64), nullable=False, index=True)
  product_id = db.Column(
      db.Integer, db.ForeignKey("products.id"), nullable=False
  )
  quantity = db.Column(db.Integer, nullable=False, default=1)

  product = db.relationship("Product")


class User(db.Model):
  __tablename__ = "users"

  id = db.Column(db.Integer, primary_key=True)
  username = db.Column(db.String(80), unique=True, nullable=False)
  password_hash = db.Column(db.String(255), nullable=False)
  role = db.Column(db.String(30), nullable=False, default="klient")


def seed_database():
  db.create_all()

  if Product.query.count() == 0:
    products = [Product(**data) for data in INITIAL_PRODUCTS]
    db.session.add_all(products)

  if not User.query.filter_by(username="admin").first():
    db.session.add(
        User(
            username="admin",
            password_hash=generate_password_hash("admin123"),
            role="Administrator",
        )
    )

  if not User.query.filter_by(username="kierownik").first():
    db.session.add(
        User(
            username="kierownik",
            password_hash=generate_password_hash("kierownik123"),
            role="Kierownik",
        )
    )

  if not User.query.filter_by(username="pracownik").first():
    db.session.add(
        User(
            username="pracownik",
            password_hash=generate_password_hash("pracownik123"),
            role="Pracownik",
        )
    )

  db.session.commit()