import uuid
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document
from mongoengine.fields import (
    BooleanField,
    DateTimeField,
    EmailField,
    ListField,
    StringField,
    UUIDField,
)
from pydantic import BaseModel, Field
from typing_extensions import Self

from shared.utils.constants import Regex
from shared.utils.datetime import datetime_to_epoch, utc_now

USER_CREDENTIALS_KEYS = [
    "password_hash",
    "previous_password_hashes",
    "verification_otp",
    "verification_expires_at",
    "last_verification_otp_sent_at",
    "reset_password_code",
    "last_reset_password_code_sent_at",
    "reset_password_code_expires_at",
]


class User(Document):
    user_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)

    firstname = StringField(required=True, min_length=3, max_length=16)
    lastname = StringField(required=True, min_length=3, max_length=16)

    email = EmailField(unique=True, required=True, regex=Regex.EMAIL)

    password_hash = StringField(required=True)
    previous_password_hashes = ListField(field=StringField(), default=[])

    profile_image_url = StringField()

    verification_otp = StringField()
    verification_expires_at = DateTimeField()
    last_verification_otp_sent_at = DateTimeField()
    is_email_verified = BooleanField(default=False)

    reset_password_code = StringField()
    reset_password_code_expires_at = DateTimeField()
    last_reset_password_code_sent_at = DateTimeField()

    created_at = DateTimeField(default=utc_now)
    updated_at = DateTimeField(default=utc_now)
    last_login = DateTimeField()

    meta = {
        "collection": "users",
        "indexes": ["user_id", "email"],
        "auto_create_index": False,
    }

    def model_to_dict(self, ignore_keys: Optional[List[str]] = []) -> Dict[str, Any]:
        """Convert the MongoEngine Document to a dictionary."""
        bson_data = self.to_mongo()
        data_dict = bson_data.to_dict()

        if ignore_keys:
            for key in ignore_keys:
                if key in data_dict:
                    del data_dict[key]

        return data_dict

    @classmethod
    def from_document(cls: Type[Self], document: Dict[str, Any]) -> Self:
        if "_id" in document:
            document.pop("_id")
        instance = cls(**document)
        return instance

    def to_response(self) -> "ResponseUser":
        return ResponseUser(
            firstname=self.firstname,
            lastname=self.lastname,
            email=self.email,
            is_email_verified=self.is_email_verified,
            created_at=datetime_to_epoch(self.created_at),
            updated_at=datetime_to_epoch(self.updated_at),
        )

    def get_id(self):
        return str(self.user_id)


class ResponseUser(BaseModel):
    firstname: str = Field(...)
    lastname: str = Field(...)
    email: str = Field(...)
    is_email_verified: bool = Field(...)
    created_at: int = Field(...)
    updated_at: int = Field(...)


class RegisterUserRequest(BaseModel):
    firstname: str = Field(..., min_length=3, max_length=16)
    lastname: str = Field(..., min_length=3, max_length=16)
    email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
    password: str = Field(..., min_length=8, max_length=72)


class LoginUserRequest(BaseModel):
    email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
    password: str = Field(..., min_length=8, max_length=72)


class VerifyEmailRequest(BaseModel):
    email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
    otp: str = Field(..., min_length=6, max_length=6)


class ResendOtpOrForgotPasswordRequest(BaseModel):
    email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
    newPassword: str = Field(..., min_length=8, max_length=72)
    code: str = Field(...)


class ChangePasswordRequest(BaseModel):
    currentPassword: str = Field(..., min_length=8, max_length=72)
    newPassword: str = Field(..., min_length=8, max_length=72)


class RefreshTokenRequest(BaseModel):
    refreshToken: Optional[str] = Field(default=None)
