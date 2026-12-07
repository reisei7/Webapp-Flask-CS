import secrets
import string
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


def hash_password(password: str) -> str:
  try:
    return generate_password_hash(password, method="bcrypt")
  except ValueError:
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
  if not password_hash or not password:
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
    password: str,
    username: str = "",
    first_name: str = "",
    last_name: str = "",
    enforce_policy: bool = True,
    min_length: int = DEFAULT_MIN_PASSWORD_LENGTH,
    forbid_user_data: bool = True,
    previous_hashes: list[str] | None = None,
) -> str | None:
  """Zwraca komunikat błędu lub None, jeśli hasło spełnia wymagania."""
  if not password:
    return "Hasło nie może być puste."

  if previous_hashes:
    for old_hash in previous_hashes:
      if verify_password(old_hash, password):
        return "Nowe hasło musi różnić się od poprzednich haseł."

  if not enforce_policy:
    if len(password) < 4:
      return "Hasło musi mieć co najmniej 4 znaki."
    return None

  effective_min = max(12, min_length)
  if len(password) < effective_min:
    return f"Hasło musi mieć co najmniej {effective_min} znaków."
  if len(password) > MAX_PASSWORD_LENGTH:
    return f"Hasło może mieć maksymalnie {MAX_PASSWORD_LENGTH} znaków."

  pw_lower = password.lower()
  if pw_lower.strip() in FORBIDDEN_PASSWORDS:
    return "To hasło znajduje się na liście haseł zakazanych."

  if forbid_user_data:
    forbidden_fragments = [
        (username or "").strip().lower(),
        (first_name or "").strip().lower(),
        (last_name or "").strip().lower(),
    ]
    for frag in forbidden_fragments:
      if len(frag) >= 2 and frag in pw_lower:
        return (
            "Hasło nie może zawierać loginu ani imienia lub nazwiska"
            " użytkownika."
        )

  return None