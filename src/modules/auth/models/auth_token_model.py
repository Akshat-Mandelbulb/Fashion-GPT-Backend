from datetime import datetime
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document
from mongoengine.fields import BooleanField, DateTimeField, DictField, StringField
from pydantic import BaseModel, Field
from typing_extensions import Self

from shared.utils.datetime import utc_now


class UserAuthTokens(Document):
    """
    Container for user authentication tokens.
    """

    jti = StringField(required=True)
    family_id = StringField(required=True)
    user_id = StringField(required=True)
    token = StringField(null=True)
    expires_at = DateTimeField(null=True)
    device_info = DictField()
    ip_address = StringField()
    is_revoked = BooleanField(default=False)
    created_at = DateTimeField(default=lambda: utc_now())

    meta = {
        "collection": "auth_tokens",
        "indexes": [
            "jti",
            "family_id",
            {"fields": ["expires_at"], "expireAfterSeconds": 0},
        ],
        "auto_create_index": True,
    }

    def model_to_dict(self, ignore_keys: Optional[List[str]] = []) -> Dict[str, Any]:
        """Convert the MongoEngine Document to a dictionary."""
        # 1. Convert the MongoEngine Document instance to a BSON-aware dictionary (SON).
        bson_data = self.to_mongo()

        # 2. Convert the BSON dictionary to a standard Python dictionary.
        #    This is necessary for final JSON serialization.
        #    We use to_dict() here, which is safer than casting dict(bson_data).
        data_dict = bson_data.to_dict()

        # 3. Handle the ignore_keys list.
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

    def to_response(
        self, access_token: str, refresh_token: str
    ) -> "ResponseUserAuthTokens":
        return ResponseUserAuthTokens(
            access_token=access_token,
            refresh_token=refresh_token,
        )


class AccessTokenModel(BaseModel):
    user_id: str = Field(...)
    email: str = Field(...)
    exp: datetime = Field(...)
    jti: str = Field(...)
    type: str = Field(default="access", frozen=True)


class RefreshTokenModel(BaseModel):
    user_id: str = Field(...)
    exp: datetime = Field(...)
    jti: str = Field(...)
    family_id: str = Field(...)
    type: str = Field(default="refresh", frozen=True)


class ResponseUserAuthTokens(BaseModel):
    access_token: str = Field(...)
    refresh_token: str = Field(...)
