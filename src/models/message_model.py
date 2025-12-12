import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Type, final

from mongoengine import Document
from mongoengine.fields import (DictField, EnumField, IntField, ListField,
                                StringField, UUIDField)
from typing_extensions import Self

from .image_model import BulkImageUploadResult


@final
class MessageRole(Enum):
    """Represents the authorized roles in a chat conversation."""

    USER = "user"
    ASSISTANT = "assistant"


class Message(Document):
    """MongoEngine Document for the 'messages' collection."""

    message_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)
    conversation_id = StringField(required=True)
    role = EnumField(MessageRole, required=True)
    text = StringField(required=True)
    images = ListField(DictField())
    created_at = IntField(default=lambda: int(datetime.now().timestamp() * 1000))

    # Meta settings
    meta = {
        "collection": "messages",
        "indexes": [
            "message_id",
            "conversation_id",
            [("conversation_id", 1), ("created_at", 1)]
        ],
        "auto_create_index": False,
    }

    @classmethod
    def from_document(cls: Type[Self], document: Dict[str, Any]) -> Self:
        """
        Instantiates a Message model instance from a raw PyMongo document dictionary.

        Args:
            document: A dictionary retrieved directly from a PyMongo query result.

        Returns:
            An instance of the Message class.
        """

        if "_id" in document:
            document.pop("_id")

        instance = cls(**document)

        return instance

    def model_to_dict(
        self, ignore_keys: Optional[List[str]] = []
    ) -> Dict[str, Any]:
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
