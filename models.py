#Modele SQLAlchemy dla produktów i elementów koszyka. Zawiera również funkcję seed_database() do inicjalizacji bazy danych z danymi startowymi.

from flask_sqlalchemy import SQLAlchemy
from seed_data import INITIAL_PRODUCTS

db = SQLAlchemy()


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


def seed_database():
  db.create_all()
  if Product.query.count() == 0:
    products = [Product(**data) for data in INITIAL_PRODUCTS]
    db.session.add_all(products)
    db.session.commit()