import secrets
import string
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from werkzeug.security import check_password_hash, generate_password_hash

FORBIDDEN_PASSWORDS = {
    "123456",
    "12345678",
    "123456789",
    "123456789012",
    "qwerty",
    "qwerty123",
    "qwertyuiop12",
    "password",
    "password123",
    "password1234",
    "admin",
    "admin123",
    "admin1234567",
    "kierownik1234",
    "pracownik1234",
    "letmein",
    "welcome",
    "abc123",
}

DEFAULT_MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128
OTP_LENGTH = 16
SPECIAL_CHARS = "!@#$%^&*()-_=+"

_argon2_hasher = PasswordHasher()


def hash_password(password: str) -> str:
  return _argon2_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
  if not password_hash or not password:
    return False
  if password_hash.startswith("$argon2"):
    try:
      return _argon2_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
      return False
  return check_password_hash(password_hash, password)


def generate_one_time_password(length: int = OTP_LENGTH) -> str:
  """Hasło jednorazowe: 16 znaków, zawiera litery, cyfry i znaki specjalne."""
  target_len = max(16, length)
  letters = string.ascii_letters
  digits = string.digits
  all_chars = letters + digits + SPECIAL_CHARS

  mandatory = [
      secrets.choice(string.ascii_lowercase),
      secrets.choice(string.ascii_uppercase),
      secrets.choice(digits),
      secrets.choice(SPECIAL_CHARS),
  ]
  rest = [secrets.choice(all_chars) for _ in range(target_len - len(mandatory))]
  combined = mandatory + rest
  secrets.SystemRandom().shuffle(combined)
  return "".join(combined)


def validate_new_password(
    password,
    username="",
    first_name="",
    last_name="",
    enforce_policy=True,
    min_length=12,
    forbid_user_data=True,
    previous_hashes=None,
):
  if previous_hashes and any(
      verify_password(h, password) for h in previous_hashes
  ):
    return "Nowe hasło musi różnić się od poprzednich haseł."
  if not enforce_policy:
    return (
        "Hasło musi mieć co najmniej 4 znaki." if len(password) < 4 else None
    )
  if len(password) < max(12, min_length):
    return f"Hasło musi mieć co najmniej {max(12, min_length)} znaków."
  if password.strip().lower() in FORBIDDEN_PASSWORDS:
    return "To hasło znajduje się na liście haseł zakazanych."
  if forbid_user_data:
    pw_lower = password.lower()
    for frag in (username, first_name, last_name):
      f = (frag or "").strip().lower()
      if len(f) >= 2 and f in pw_lower:
        return (
            "Hasło nie może zawierać loginu ani imienia lub nazwiska"
            " użytkownika."
        )
  return None