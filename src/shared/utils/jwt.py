import hashlib
import secrets
import string
from datetime import datetime
from typing import Dict, Tuple, Union

import bcrypt
import jwt

from config import Config
from shared.utils.datetime import get_expiry_datetime


def text_to_sha256_hexdigits_bytes(text: str) -> bytes:
    return hashlib.sha256(text.encode()).hexdigest().encode()


def hash_text(text: str) -> str:
    salt = bcrypt.gensalt()
    hashed_text = bcrypt.hashpw(text_to_sha256_hexdigits_bytes(text), salt)
    return hashed_text.decode()


def compare_hash(text: str, hashed_text: str) -> bool:
    return bcrypt.checkpw(text_to_sha256_hexdigits_bytes(text), hashed_text.encode())


def generate_otp(
    length: int = 6, expiry_minutes: int = 10
) -> Tuple[str, bytes, datetime]:
    plain_otp = "".join(secrets.choice(string.digits) for _ in range(length))
    hashed_otp = bcrypt.hashpw(plain_otp.encode("utf-8"), bcrypt.gensalt())
    expires_at = get_expiry_datetime(expiry_minutes)

    return plain_otp, hashed_otp, expires_at


def verify_otp(otp: str, hashed_otp: str):
    return bcrypt.checkpw(otp.encode(), hashed_otp.encode())


def generate_token(payload: Dict[str, Union[int, str, bool]]) -> str:
    return jwt.encode(
        payload, key=Config.JWT_SECRET_KEY, algorithm=Config.JWT_ALGORITHM
    )


def decode_token(token: str):
    return jwt.decode(
        token,
        Config.JWT_SECRET_KEY,
        Config.JWT_ALGORITHM,
        options={"verify_signature": True, "require": ["exp"], "verify_exp": True},
    )
