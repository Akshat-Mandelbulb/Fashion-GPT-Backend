import hashlib
import secrets
import string
from datetime import datetime
from typing import Tuple

import bcrypt

from shared.utils.datetime import get_expiry_datetime


def text_to_sha256_hexdigits_bytes(text: str) -> bytes:
    return hashlib.sha256(text.encode()).hexdigest().encode()


def hash_text(text: str) -> str:
    salt = bcrypt.gensalt()
    hashed_text = bcrypt.hashpw(text_to_sha256_hexdigits_bytes(text), salt)
    return hashed_text.decode()


def generate_otp(
    length: int = 6, expiry_minutes: int = 10
) -> Tuple[str, bytes, datetime]:
    plain_otp = "".join(secrets.choice(string.digits) for _ in range(length))
    hashed_otp = bcrypt.hashpw(plain_otp.encode("utf-8"), bcrypt.gensalt())
    expires_at = get_expiry_datetime(expiry_minutes)

    return plain_otp, hashed_otp, expires_at
