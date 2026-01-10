import datetime
import logging
import secrets
from http.client import BAD_REQUEST, TOO_MANY_REQUESTS, UNAUTHORIZED
from typing import Any, Dict, Optional, Tuple
from uuid import uuid4

from pymongo.errors import DuplicateKeyError

from config import Config
from database import get_db
from modules.auth.models.auth_token_model import (
    AccessTokenModel,
    RefreshTokenModel,
    UserAuthTokens,
)
from modules.user.models.user_model import (
    ChangePasswordRequest,
    LoginUserRequest,
    RegisterUserRequest,
    ResendOtpOrForgotPasswordRequest,
    ResetPasswordRequest,
    User,
    VerifyEmailRequest,
)
from modules.user.services.user_service import UserService
from shared.services.azure_email_service import AzureEmailService
from shared.utils.constants import (
    VERIFICATION_EMAIL_VALIDITY,
    ErrorCodes,
    ErrorMessages,
)
from shared.utils.datetime import (
    get_expiry_datetime,
    is_expired,
    utc_now,
)
from shared.utils.exceptions import AppError
from shared.utils.jwt import (
    compare_hash,
    decode_token,
    generate_otp,
    generate_token,
    hash_text,
    verify_otp,
)

logger = logging.getLogger(__name__)


class AuthService:
    @classmethod
    async def register(cls, request: RegisterUserRequest) -> bool:
        existed_user = await UserService.find_user_by_query({"email": request.email})

        if existed_user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_ALREADY_EXISTS,
                message=ErrorMessages.USER_EMAIL_ALREADY_EXISTS,
            )

        password_hash = hash_text(request.password)
        otp, hashed_otp, expired_at = generate_otp(
            expiry_minutes=VERIFICATION_EMAIL_VALIDITY
        )

        email_service = AzureEmailService()
        await email_service.send_verification_email(
            email=request.email, verification_code=otp
        )

        db = await get_db()
        users_collection = db.get_collection("users")

        user = User(
            firstname=request.firstname,
            lastname=request.lastname,
            email=request.email,
            password_hash=password_hash,
            verification_otp=hashed_otp,
            verification_expires_at=expired_at,
        )

        try:
            await users_collection.insert_one(user.to_mongo())
        except DuplicateKeyError:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_ALREADY_EXISTS,
                message=ErrorMessages.USER_EMAIL_ALREADY_EXISTS,
            )

        return True

    @classmethod
    async def verify_email(
        cls,
        request: VerifyEmailRequest,
        ip_address: Optional[str],
        device_info: Dict[str, Any],
    ) -> Tuple[str, AccessTokenModel, str, RefreshTokenModel]:
        user = await UserService.find_user_by_query(
            {"email": request.email}, protect_credentials=False
        )

        if not user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_NOT_EXISTS,
                message=ErrorMessages.USER_NOT_EXISTS,
            )

        if not user.verification_otp or is_expired(user.verification_expires_at):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.OTP_EXPIRED,
                message=ErrorMessages.OTP_EXPIRED,
            )

        if not verify_otp(request.otp, user.verification_otp):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.INVALID_OTP,
                message=ErrorMessages.INVALID_OTP,
            )

        db = await get_db()
        users_collection = db.get_collection("users")
        await users_collection.update_one(
            {"user_id": str(user.user_id)},
            {
                "$set": {
                    "is_email_verified": True,
                    "last_login": utc_now(),
                },
                "$unset": {
                    "verification_otp": "",
                    "verification_expires_at": "",
                    "reset_password_code": "",
                    "reset_password_code_expires_at": "",
                },
            },
        )

        (
            auth_token,
            access_token,
            access_token_payload,
            refresh_token,
            refresh_token_payload,
        ) = await cls.create_user_auth_token(
            user, ip_address, device_info, family_id=str(uuid4())
        )

        auth_tokens_collection = db.get_collection("auth_tokens")
        await auth_tokens_collection.insert_one(auth_token.to_mongo())

        return access_token, access_token_payload, refresh_token, refresh_token_payload

    @classmethod
    async def resend_otp(cls, request: ResendOtpOrForgotPasswordRequest) -> bool:
        user = await UserService.find_user_by_query(
            {"email": request.email}, include_keys=["last_verification_otp_sent_at"]
        )

        if not user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_NOT_EXISTS,
                message=ErrorMessages.USER_NOT_EXISTS,
            )

        if user.is_email_verified:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.ALREADY_VERIFIED,
                message=ErrorMessages.ALREADY_VERIFIED,
            )

        last_sent = user.last_verification_otp_sent_at
        if last_sent:
            time_since_last = utc_now() - last_sent.replace(
                tzinfo=datetime.timezone.utc
            )
            if time_since_last.total_seconds() < Config.EMAIL_RESEND_COOLDOWN_SECONDS:
                raise AppError(
                    status_code=TOO_MANY_REQUESTS,
                    code=ErrorCodes.TOO_MANY_REQUESTS,
                    message=ErrorMessages.TOO_MANY_EMAIL_REQUESTS,
                )

        otp, hashed_otp, expired_at = generate_otp(
            expiry_minutes=VERIFICATION_EMAIL_VALIDITY
        )
        email_service = AzureEmailService()
        await email_service.send_verification_email(
            email=request.email, verification_code=otp
        )

        db = await get_db()
        users_collection = db.get_collection("users")
        await users_collection.update_one(
            {"user_id": str(user.user_id)},
            {
                "$set": {
                    "verification_otp": hashed_otp.decode(),
                    "verification_expires_at": expired_at,
                    "last_verification_otp_sent_at": utc_now(),
                }
            },
        )

        return True

    @classmethod
    async def login(
        cls,
        request: LoginUserRequest,
        ip_address: Optional[str],
        device_info: Dict[str, Any],
    ) -> Tuple[str, AccessTokenModel, str, RefreshTokenModel]:
        existed_user = await UserService.find_user_by_query(
            {"email": request.email}, protect_credentials=False
        )

        user = existed_user if existed_user else cls.create_dummy_user()

        is_password_valid = compare_hash(request.password, user.password_hash)

        if not existed_user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_NOT_EXISTS,
                message=ErrorMessages.USER_NOT_EXISTS,
            )

        if not user.is_email_verified:
            raise AppError(
                status_code=401,
                code=ErrorCodes.UNVERIFIED,
                message=ErrorMessages.UNVERIFIED,
            )

        if not is_password_valid:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.INVALID_CREDENTIALS,
                message=ErrorMessages.INVALID_CREDENTIALS,
            )

        user.last_login = utc_now()

        db = await get_db()

        users_collection = db.get_collection("users")
        await users_collection.update_one(
            {"user_id": str(user.user_id)},
            {
                "$set": {
                    "last_login": user.last_login,
                }
            },
        )

        (
            auth_token,
            access_token,
            access_token_payload,
            refresh_token,
            refresh_token_payload,
        ) = await cls.create_user_auth_token(
            user, ip_address, device_info, family_id=str(uuid4())
        )

        auth_tokens_collection = db.get_collection("auth_tokens")
        await auth_tokens_collection.insert_one(auth_token.to_mongo().to_dict())

        return access_token, access_token_payload, refresh_token, refresh_token_payload

    @classmethod
    async def forgot_password(cls, request: ResendOtpOrForgotPasswordRequest) -> bool:
        user = await UserService.find_user_by_query(
            {"email": request.email}, include_keys=["last_reset_password_code_sent_at"]
        )

        if not user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_NOT_EXISTS,
                message=ErrorMessages.USER_NOT_EXISTS,
            )

        last_sent = user.last_reset_password_code_sent_at
        if last_sent:
            time_since_last = utc_now() - last_sent.replace(
                tzinfo=datetime.timezone.utc
            )
            if time_since_last.total_seconds() < Config.EMAIL_RESEND_COOLDOWN_SECONDS:
                raise AppError(
                    status_code=TOO_MANY_REQUESTS,
                    code=ErrorCodes.TOO_MANY_REQUESTS,
                    message=ErrorMessages.TOO_MANY_EMAIL_REQUESTS,
                )

        reset_token = secrets.token_urlsafe(32)
        expires_at = get_expiry_datetime(VERIFICATION_EMAIL_VALIDITY)

        email_service = AzureEmailService()
        await email_service.send_reset_password_email(
            email=request.email,
            redirect_link=f"{Config.FRONTEND_BASE_URL}/reset-password?email={request.email}&code={reset_token}",
        )

        db = await get_db()
        users_collection = db.get_collection("users")
        await users_collection.update_one(
            {"user_id": str(user.user_id)},
            {
                "$set": {
                    "reset_password_code": reset_token,
                    "reset_password_code_expires_at": expires_at,
                    "last_reset_password_code_sent_at": utc_now(),
                },
                "$unset": {
                    "verification_otp": "",
                    "verification_expires_at": "",
                },
            },
        )

        return True

    @classmethod
    async def reset_password(cls, request: ResetPasswordRequest):
        user = await UserService.find_user_by_query(
            {"email": request.email}, protect_credentials=False
        )

        if not user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_NOT_EXISTS,
                message=ErrorMessages.USER_NOT_EXISTS,
            )

        if not user.reset_password_code_expires_at or is_expired(
            user.reset_password_code_expires_at
        ):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.CODE_EXPIRED,
                message=ErrorMessages.CODE_EXPIRED,
            )

        if request.code != user.reset_password_code:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.INVALID_CODE,
                message=ErrorMessages.INVALID_CODE,
            )

        all_password_hashes = user.previous_password_hashes + [user.password_hash]

        for old_hash in all_password_hashes:
            if old_hash and compare_hash(request.newPassword, old_hash):
                raise AppError(
                    status_code=BAD_REQUEST,
                    code=ErrorCodes.PASSWORD_REUSED,
                    message=ErrorMessages.PASSWORD_REUSED,
                )

        new_password_hash = hash_text(request.newPassword)

        db = await get_db()
        users_collection = db.get_collection("users")

        await users_collection.update_one(
            {"user_id": str(user.user_id)},
            {
                "$set": {"password_hash": new_password_hash, "is_email_verified": True},
                "$push": {
                    "previous_password_hashes": {
                        "$each": [user.password_hash],
                        "$slice": -2,
                    }
                },
                "$unset": {
                    "reset_password_code": "",
                    "reset_password_code_expires_at": "",
                    "verification_otp": "",
                    "verification_expires_at": "",
                },
            },
        )

    @classmethod
    async def change_password(cls, user_id: str, request: ChangePasswordRequest):
        user = await UserService.find_user_by_query(
            {"user_id": user_id}, protect_credentials=False
        )

        if not user:
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.USER_NOT_EXISTS,
                message=ErrorMessages.USER_NOT_EXISTS,
            )

        if not compare_hash(request.currentPassword, user.password_hash):
            raise AppError(
                status_code=BAD_REQUEST,
                code=ErrorCodes.INCORRECT_CURRENT_PASSWORD,
                message=ErrorMessages.INCORRECT_CURRENT_PASSWORD,
            )

        all_password_hashes = user.previous_password_hashes + [user.password_hash]

        for old_hash in all_password_hashes:
            if old_hash and compare_hash(request.newPassword, old_hash):
                raise AppError(
                    status_code=BAD_REQUEST,
                    code=ErrorCodes.PASSWORD_REUSED,
                    message=ErrorMessages.PASSWORD_REUSED,
                )

        new_password_hash = hash_text(request.newPassword)

        db = await get_db()
        users_collection = db.get_collection("users")

        await users_collection.update_one(
            {"user_id": str(user.user_id)},
            {
                "$set": {"password_hash": new_password_hash},
                "$push": {
                    "previous_password_hashes": {
                        "$each": [user.password_hash],
                        "$slice": -2,
                    }
                },
            },
        )

    @classmethod
    async def logout(cls, access_token: Optional[str], refresh_token: Optional[str]):
        db = await get_db()
        if access_token:
            access_token_model = AccessTokenModel.model_validate(
                decode_token(access_token)
            )
            blacklists_collection = db.get_collection("blacklist_tokens")
            await blacklists_collection.insert_one(access_token_model.model_dump())

        if refresh_token:
            refresh_token_model = RefreshTokenModel.model_validate(
                decode_token(refresh_token)
            )
            auth_tokens_collection = db.get_collection("auth_tokens")
            await auth_tokens_collection.update_one(
                {"jti": str(refresh_token_model.jti)},
                {"$set": {"is_revoked": True}},
            )

    @classmethod
    async def refresh_token(
        cls,
        refresh_token_model: RefreshTokenModel,
        ip_address: Optional[str],
        device_info: Dict[str, Any],
    ):
        db = await get_db()
        auth_tokens_collection = db.get_collection("auth_tokens")
        auth_token_updation = await auth_tokens_collection.update_one(
            {
                "jti": refresh_token_model.jti,
                "is_revoked": False,
                "expires_at": {"$gt": utc_now()},
            },
            {"$set": {"is_revoked": True}},
        )

        if not auth_token_updation.modified_count:
            token = await auth_tokens_collection.find_one(
                {"jti": refresh_token_model.jti}, {"_id": 0}
            )

            if token:
                token_model = UserAuthTokens(**token)
                if token_model.is_revoked:
                    logger.warning(
                        msg="Theft attempt detected for jti: {}".format(token_model.jti)
                    )
                    await auth_tokens_collection.update_many(
                        {
                            "family_id": refresh_token_model.family_id,
                            "is_revoked": False,
                        },
                        {"$set": {"is_revoked": True}},
                    )

            raise AppError(
                status_code=UNAUTHORIZED,
                code=ErrorCodes.UNAUTHORIZED,
                message=ErrorMessages.UNAUTHORIZED,
            )

        user = await UserService.find_user_by_query(
            {"user_id": refresh_token_model.user_id}
        )
        if not user:
            raise AppError(
                status_code=UNAUTHORIZED,
                code=ErrorCodes.UNAUTHORIZED,
                message=ErrorMessages.UNAUTHORIZED,
            )

        (
            auth_token,
            access_token,
            access_token_payload,
            refresh_token,
            refresh_token_payload,
        ) = await cls.create_user_auth_token(
            user, ip_address, device_info, family_id=refresh_token_model.family_id
        )

        await auth_tokens_collection.insert_one(auth_token.to_mongo())

        return access_token, access_token_payload, refresh_token, refresh_token_payload

    @classmethod
    async def create_user_auth_token(
        cls,
        user: User,
        ip_address: Optional[str],
        device_info: Dict[str, Any],
        family_id: str,
    ):
        access_token, access_token_payload, refresh_token, refresh_token_payload = (
            cls.generate_jwt_tokens(user, family_id)
        )

        auth_token = UserAuthTokens()
        auth_token.jti = refresh_token_payload.jti
        auth_token.user_id = refresh_token_payload.user_id
        auth_token.token = refresh_token
        auth_token.expires_at = refresh_token_payload.exp
        auth_token.device_info = device_info
        auth_token.ip_address = ip_address
        auth_token.family_id = family_id

        return (
            auth_token,
            access_token,
            access_token_payload,
            refresh_token,
            refresh_token_payload,
        )

    @staticmethod
    def generate_jwt_tokens(
        user: User, family_id: str
    ) -> Tuple[str, AccessTokenModel, str, RefreshTokenModel]:
        access_token_expiry = get_expiry_datetime(
            minutes=Config.ACCESS_TOKEN_EXPIRE_MINUTES
        )
        access_token_payload = AccessTokenModel(
            user_id=str(user.user_id),
            email=user.email,
            exp=access_token_expiry,
            jti=str(uuid4()),
        )

        refresh_token_expiry = get_expiry_datetime(
            minutes=Config.REFRESH_TOKEN_EXPIRE_MINUTES
        )
        refresh_token_payload = RefreshTokenModel(
            user_id=str(user.user_id),
            exp=refresh_token_expiry,
            jti=str(uuid4()),
            family_id=family_id,
        )

        access_token = generate_token(access_token_payload.model_dump())
        refresh_token = generate_token(refresh_token_payload.model_dump())

        return access_token, access_token_payload, refresh_token, refresh_token_payload

    @staticmethod
    def create_dummy_user():
        user = User()
        user.email = "dummy@dummy.com"
        user.password_hash = "dummy"
        user.is_email_verified = False
        user.last_login = utc_now()
        user.previous_password_hashes = []
        return user
