"""Password hashing and token hashing. Tokens are random; only HMAC-SHA256 digests are stored."""

import asyncio
import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()  # Argon2id with the library defaults


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


async def hash_password_async(password: str) -> str:
    """Argon2 is slow on purpose: run it off the event loop so other requests keep flowing."""
    return await asyncio.to_thread(hash_password, password)


async def verify_password_async(password_hash: str, password: str) -> bool:
    return await asyncio.to_thread(verify_password, password_hash, password)


# Verified against when the email is unknown, so an unknown email costs the same time as a
# wrong password.
DUMMY_HASH = hash_password("not-a-real-password-just-for-timing")


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(key: bytes, token: str) -> str:
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
