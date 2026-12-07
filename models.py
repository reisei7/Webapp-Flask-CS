from datetime import datetime, timezone
from extensions import db
from password_policy import hash_password
from seed_data import INITIAL_PRODUCTS

VALID_ROLES = ["Gość", "Pracownik", "Kierownik", "Administrator"]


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
  first_name = db.Column(db.String(80), nullable=False, default="")
  last_name = db.Column(db.String(80), nullable=False, default="")
  password_hash = db.Column(db.String(255), nullable=False)
  role = db.Column(db.String(30), nullable=False, default="Gość")
  is_active = db.Column(db.Boolean, nullable=False, default=True)
  must_change_password = db.Column(db.Boolean, nullable=False, default=False)
  is_temp_password = db.Column(db.Boolean, nullable=False, default=False)
  temp_password_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)
  password_changed_at = db.Column(
      db.DateTime(timezone=True),
      nullable=False,
      default=lambda: datetime.now(timezone.utc),
  )

  password_history = db.relationship(
      "PasswordHistory",
      backref="user",
      cascade="all, delete-orphan",
      order_by="PasswordHistory.created_at.desc()",
  )


class PasswordHistory(db.Model):
  __tablename__ = "password_history"

  id = db.Column(db.Integer, primary_key=True)
  user_id = db.Column(
      db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
  )
  password_hash = db.Column(db.String(255), nullable=False)
  created_at = db.Column(
      db.DateTime(timezone=True),
      nullable=False,
      default=lambda: datetime.now(timezone.utc),
  )


class SystemSettings(db.Model):
  __tablename__ = "system_settings"

  id = db.Column(db.Integer, primary_key=True)
  enforce_password_policy = db.Column(db.Boolean, nullable=False, default=True)
  min_password_length = db.Column(db.Integer, nullable=False, default=12)
  forbid_user_data_in_password = db.Column(
      db.Boolean, nullable=False, default=True
  )
  password_max_age_days = db.Column(db.Integer, nullable=False, default=90)
  session_idle_minutes = db.Column(db.Integer, nullable=False, default=15)
  password_history_limit = db.Column(db.Integer, nullable=False, default=5)
  temp_password_ttl_hours = db.Column(db.Integer, nullable=False, default=12)


def get_or_create_settings() -> SystemSettings:
  settings = db.session.get(SystemSettings, 1)
  if not settings:
    settings = SystemSettings(id=1)
    db.session.add(settings)
    db.session.commit()
  return settings


def _ensure_seed_user(
    username: str,
    first_name: str,
    last_name: str,
    raw_password: str,
    role: str,
):
  existing = User.query.filter_by(username=username).first()
  if not existing:
    h = hash_password(raw_password)
    u = User(
        username=username,
        first_name=first_name,
        last_name=last_name,
        password_hash=h,
        role=role,
        is_active=True,
        must_change_password=False,
        is_temp_password=False,
    )
    db.session.add(u)
    db.session.flush()
    db.session.add(PasswordHistory(user_id=u.id, password_hash=h))


def seed_database():
  db.create_all()
  get_or_create_settings()

  if Product.query.count() == 0:
    products = [Product(**data) for data in INITIAL_PRODUCTS]
    db.session.add_all(products)

  # 6 użytkowników testowych
  _ensure_seed_user("admin", "Adam", "Nowak", "admin1234567", "Administrator")
  _ensure_seed_user(
      "kierownik", "Katarzyna", "Kowalska", "kierownik1234", "Kierownik"
  )
  _ensure_seed_user(
      "pracownik1", "Marek", "Zielinski", "pracownik1234", "Pracownik"
  )
  _ensure_seed_user(
      "pracownik2", "Anna", "Wisniewska", "pracownik5678", "Pracownik"
  )
  _ensure_seed_user("gosc1", "Piotr", "Wojcik", "gosc12345678", "Gość")
  _ensure_seed_user("gosc2", "Ewa", "Kaminska", "gosc87654321", "Gość")

  db.session.commit()