"""Kiểm tra tài khoản và tạo phiên; không giữ connection khi tính Argon2."""
from datetime import datetime, timedelta, timezone
import re
from secrets import token_urlsafe
from unicodedata import category

from app.database import DataSourceError, database_connection
from app.repositories import session_repository, user_repository
from app.security.auth_limits import hash_slots
from app.security.auth_security import (
    check_password, dummy_password_hash, hash_password, session_hash, session_lifetime,
)

LOGIN_ERROR = "Email hoặc mật khẩu không đúng."
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
COMMON_PASSWORDS = {
    "passwordpassword", "password12345678", "123456789012345", "1234567890123456",
    "qwertyuiopasdfgh", "qwerty123456789", "letmeinletmein1", "iloveyouiloveyou",
    "123456789abcdef", "abcdefghijklmnop",
}


def normalize_email(email):
    return email.strip().lower()


def valid_email(email):
    if not (0 < len(email) <= 254 and EMAIL_PATTERN.fullmatch(email)):
        return False
    local, domain = email.split("@")
    return (not local.startswith(".") and not local.endswith(".") and ".." not in local
            and all(0 < len(label) <= 63 and not label.startswith("-") and not label.endswith("-")
                    for label in domain.split(".")))


def display_name(value):
    name = " ".join(value.split())
    return name if 1 <= len(name) <= 60 and not any(category(char).startswith("C") for char in name) else None


def password_error(password, email, name):
    if not 15 <= len(password) <= 128:
        return "Mật khẩu phải có từ 15 đến 128 ký tự."
    if (password.casefold().strip() in COMMON_PASSWORDS or len(set(password)) < 2
            or password.casefold().strip() in {email.casefold(), name.casefold()}):
        return "Mật khẩu này quá dễ đoán. Hãy chọn một cụm từ dài khác."
    return None


def registration_data(form):
    email = normalize_email(form.get("email", ""))
    name = " ".join(form.get("display_name", "").split())
    password = form.get("password", "")
    errors = {}
    if not valid_email(email):
        errors["email"] = "Nhập một địa chỉ email hợp lệ."
    if not display_name(name):
        errors["display_name"] = "Nhập tên hiển thị từ 1 đến 60 ký tự."
    if error := password_error(password, email, name):
        errors["password"] = error
    if not form.get("confirm") or form["confirm"] != password:
        errors["confirm"] = "Mật khẩu xác nhận chưa khớp."
    return {"email": email[:254], "display_name": name[:60]}, errors


def _with_hash_slot(operation):
    if not hash_slots.acquire(blocking=False):
        raise DataSourceError("Xác thực đang bận.")
    try:
        return operation()
    finally:
        hash_slots.release()


def _new_session(connection, user_id, remember, old_hash):
    token = token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=session_lifetime(remember))
    session_repository.revoke_session(connection, old_hash)
    session_repository.create_session(connection, user_id, session_hash(token), expires_at)
    return token


def register(values, password, old_hash=None):
    hashed = _with_hash_slot(lambda: hash_password(password))
    with database_connection() as connection, connection.begin():
        user_id = user_repository.create_user(connection, password_hash=hashed, **values)
        return _new_session(connection, user_id, False, old_hash) if user_id is not None else None


def login(email, password, remember, old_hash=None):
    if not valid_email(email) or not 0 < len(password) <= 128:
        return None
    user = user_repository.credentials(email)
    def verify():
        return check_password(user["password_hash"] if user else dummy_password_hash(), password)
    correct = _with_hash_slot(verify)
    if not user or not correct or not user["is_active"]:
        return None
    with database_connection() as connection, connection.begin():
        user_id = user_repository.mark_login(connection, user["id"], user["password_hash"])
        return _new_session(connection, user_id, remember, old_hash) if user_id is not None else None


def logout(token_hash):
    with database_connection() as connection, connection.begin():
        session_repository.revoke_session(connection, token_hash)
