import logging

import jwt
from quart import g, request

from database import get_db
from modules.auth.models.auth_token_model import AccessTokenModel
from shared.utils.exceptions import UnauthorizedError
from shared.utils.jwt import decode_token

logger = logging.getLogger(__name__)

PUBLIC_ROUTES = [
    "api.auth.register",
    "api.auth.verify_email",
    "api.auth.resend_otp",
    "api.auth.forgot_password",
    "api.auth.reset_password",
    "api.auth.login",
    "api.auth.refresh_token",
]

# src/modules/auth/middlewares/auth_middleware.py


async def authenticate_request():
    # 1. Check if route is public
    if request.endpoint in PUBLIC_ROUTES:
        return None  # Let the request proceed

    # 2. Extract Token (Check Cookies first, then Header)
    token = request.cookies.get("accessToken")
    if token:
        logger.info("Got Token From Cookies")
    else:
        auth_header = request.headers.get("Authorization")
        logger.info("Got Token From Header")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

    if not token:
        logger.error("No token provided")
        raise UnauthorizedError()

    # 3. Verify Token
    try:
        decoded_token = decode_token(token)
        # Validate structure
        token_model = AccessTokenModel(**decoded_token)

        db = await get_db()
        blacklist_tokens_collection = db.get_collection("blacklist_tokens")
        blacklisted_token = await blacklist_tokens_collection.find_one(
            {"jti": token_model.jti}
        )
        if blacklisted_token:
            logger.error("Token blacklisted")
            raise UnauthorizedError()

        g.user_id = token_model.user_id
    except jwt.ExpiredSignatureError:
        logger.error("Token expired")
        raise UnauthorizedError()
    except jwt.InvalidTokenError:
        logger.error("Invalid token")
        raise UnauthorizedError()
    except Exception as e:
        raise e

    return None
