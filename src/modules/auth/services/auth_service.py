from typing import Optional

from database import get_db
from modules.auth.models.user_model import RegisterUserRequest, User
from shared.services.azure_email_service import AzureEmailService
from shared.utils.constants import ErrorCodes, ErrorMessages
from shared.utils.exceptions import AppError
from shared.utils.jwt import generate_otp, hash_text


class AuthService:
    @classmethod
    async def register(cls, request: RegisterUserRequest) -> bool:
        existed_user = await cls.find_user_by_email(request.email)

        if existed_user:
            raise AppError(
                status_code=400,
                code=ErrorCodes.USER_ALREADY_EXISTS,
                message=ErrorMessages.USER_EMAIL_ALREADY_EXISTS,
            )

        password_hash = hash_text(request.password)
        otp, hashed_otp, expired_at = generate_otp()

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
            hashed_otp=hashed_otp,
            expires_at=expired_at,
        )
        await users_collection.insert_one(user.to_mongo())

        return True

    @staticmethod
    async def find_user_by_email(email: str) -> Optional[User]:
        db = await get_db()
        users_collection = db.get_collection("users")

        existed_user = await users_collection.find_one(
            {"email": email}, projection={"_id": 0}
        )

        if not existed_user:
            return None

        return User(**existed_user)
