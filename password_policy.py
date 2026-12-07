from werkzeug.security import check_password_hash, generate_password_hash

# Lista najczęstszych, słabych i domyślnych haseł zakazanych (NIST SP 800-63B-4)
FORBIDDEN_PASSWORDS = {
    "123456",
    "12345678",
    "123456789",
    "qwerty",
    "qwerty123",
    "password",
    "password123",
    "admin",
    "admin123",
    "admin1234",
    "test1234",
    "kierownik123",
    "pracownik123",
    "letmein",
    "welcome",
    "abc123",
}

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


def hash_password(password: str) -> str:
  try:
    return generate_password_hash(password, method="bcrypt")
  except ValueError:
    # Bezpieczny fallback do wbudowanego wolnego KDF (scrypt), gdy brak pakietu bcrypt
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
  if not password_hash or not password:
    return False
  return check_password_hash(password_hash, password)


def validate_password_nist(password: str, username: str = "") -> str | None:
  """Zwraca komunikat błędu lub None, jeśli hasło spełnia wytyczne NIST SP 800-63B-4.

  Nie wymusza złożoności znaków (wielkie litery, cyfry, znaki specjalne);
  wymaga odpowiedniej długości i sprawdza listę haseł zakazanych.
  """
  if len(password) < MIN_PASSWORD_LENGTH:
    return f"Hasło musi mieć co najmniej {MIN_PASSWORD_LENGTH} znaków."
  if len(password) > MAX_PASSWORD_LENGTH:
    return f"Hasło może mieć maksymalnie {MAX_PASSWORD_LENGTH} znaków."

  normalized = password.strip().lower()
  if normalized in FORBIDDEN_PASSWORDS:
    return (
        "To hasło znajduje się na liście haseł zakazanych. Wybierz inne hasło."
    )

  if username and normalized == username.strip().lower():
    return "Hasło nie może być takie samo jak login."

  return None