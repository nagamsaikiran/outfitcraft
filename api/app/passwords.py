"""Turns passwords into hashes that cannot be turned back."""

from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# The settings OWASP recommends for a server with little memory:
# https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
_hasher = PasswordHasher(memory_cost=19 * 1024, time_cost=2, parallelism=1)
# Each check needs 19 MB, so many at once could fill the memory.
_one_at_a_time = Lock()

# Checked when nobody has the email address, so that the answer takes as long.
_NOBODYS_HASH = _hasher.hash("nobody has this password")


def hash_password(password: str) -> str:
    with _one_at_a_time:
        return _hasher.hash(password)


def is_right(password: str, password_hash: str | None) -> bool:
    with _one_at_a_time:
        try:
            _hasher.verify(password_hash or _NOBODYS_HASH, password)
        except VerifyMismatchError:
            return False
    return password_hash is not None
