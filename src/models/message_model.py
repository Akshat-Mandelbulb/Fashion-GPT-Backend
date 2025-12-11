import uuid as uuid_lib
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Type, final

from mongoengine import Document
from mongoengine.fields import (DictField, EnumField, IntField, ListField,
                                StringField)
from typing_extensions import Self

from .image_model import BulkImageUploadResult


@final
class MessageRole(Enum):
    """Represents the authorized roles in a chat conversation."""

    USER = "user"
    ASSISTANT = "assistant"


class Message(Document):
    """MongoEngine Document for the 'messages' collection."""

    _id = StringField(primary_key=True, default=lambda: str(uuid_lib.uuid4()))
    conversation_id = StringField(required=True)
    role = EnumField(MessageRole, required=True)
    text = StringField(required=True)
    images = ListField(DictField())
    created_at = IntField(default=lambda: int(datetime.now().timestamp() * 1000))

    # Meta settings
    meta = {
        "collection": "messages",
        "indexes": [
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

        # Instantiate the model using the remaining dictionary fields as keyword arguments.
        #    Note: This does not validate against schema unless explicitly configured.
        instance = cls(**document)

        return instance

    def model_to_dict(
        self, ignore_keys: Optional[List[str]] = [], _id_check: Optional[bool] = True
    ) -> Dict[str, Any]:
        """Convert the MongoEngine Document to a dictionary."""
        # 1. Convert the MongoEngine Document instance to a BSON-aware dictionary (SON).
        bson_data = self.to_mongo()

        # 2. Convert the BSON dictionary to a standard Python dictionary.
        #    This is necessary for final JSON serialization.
        #    We use to_dict() here, which is safer than casting dict(bson_data).
        data_dict = bson_data.to_dict()

        # 3. Add the 'id' field, converting the BSON '_id' to a string.
        #    This is standard practice for APIs.
        if _id_check and "_id" in data_dict:
            if "id" not in data_dict:
                data_dict["id"] = str(data_dict.pop("_id"))
            else:
                data_dict.pop("_id")

        # 4. Handle the ignore_keys list.
        if ignore_keys:
            for key in ignore_keys:
                # We check both the standard field name and the new 'id' field
                if key in data_dict:
                    del data_dict[key]
                elif key == "id" and "id" in data_dict:
                    del data_dict["id"]

        return data_dict
