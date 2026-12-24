"""Cập nhật hồ sơ theo thành viên đã xác thực và đổi mật khẩu nguyên tử."""
from app.database import database_connection
from app.personal_database import personal_connection
from app.repositories import avatar_repository, session_repository, user_repository
from app.security.auth_security import check_password, hash_password
from app.services.auth_service import _with_hash_slot, password_error


class ProfileError(ValueError):
    pass


def _lock_member(connection, member, token_hash):
    current = user_repository.lock_account(connection, member["id"])
    if not current or not session_repository.active_session(connection, member["id"], token_hash):
        raise ProfileError("Phiên đã hết hạn. Hãy đăng nhập lại.")
    return current


def update_profile(member, token_hash, name, image=None, remove=False):
    id_ = member["id"]
    with personal_connection(id_, write=True) as connection:
        _lock_member(connection, member, token_hash)
        user_repository.set_display_name(connection, id_, name)
        if image is not None:
            return avatar_repository.store_avatar(connection, id_, image)
        if remove:
            avatar_repository.remove_avatar(connection, id_)
            return None
        return member.get("avatar_version")


def change_password(member, token_hash, current, new, confirm):
    if not 0 < len(current) <= 128:
        raise ProfileError("Nhập mật khẩu hiện tại.")
    if current == new:
        raise ProfileError("Mật khẩu mới phải khác mật khẩu hiện tại.")
    if error := password_error(new, member["email"], member["display_name"]):
        raise ProfileError(error)
    if new != confirm:
        raise ProfileError("Mật khẩu xác nhận chưa khớp.")
    old_hash = user_repository.account_credentials(member["id"])

    def verify_and_hash():
        if not old_hash or not check_password(old_hash, current):
            raise ProfileError("Mật khẩu hiện tại không đúng.")
        return hash_password(new)

    encoded = _with_hash_slot(verify_and_hash)
    with database_connection() as connection, connection.begin():
        if _lock_member(connection, member, token_hash) != old_hash:
            raise ProfileError("Mật khẩu đã thay đổi. Hãy đăng nhập lại.")
        user_repository.set_password(connection, member["id"], encoded)
        session_repository.revoke_all(connection, member["id"])
