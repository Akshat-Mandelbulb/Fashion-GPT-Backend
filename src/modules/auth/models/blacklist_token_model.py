from mongoengine import Document
from mongoengine.fields import (
    DateTimeField,
    StringField,
    UUIDField,
)


class BlacklistToken(Document):
    jti = UUIDField(required=True, unique=True)
    access_token = StringField(required=True, unique=True)
    expires_at = DateTimeField(required=True)

    meta = {
        "collection": "blacklist_tokens",
        "indexes": [
            "jti",
            {"fields": ["expires_at"], "expireAfterSeconds": 0},
        ],
        "auto_create_index": False,
    }
