import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document
from mongoengine.fields import (FloatField, IntField, ListField, StringField,
                                UUIDField)
from pydantic import BaseModel, Field
from typing_extensions import Self

from utils.datetime import getCurrentEpochInUTC


class Conversation(Document):
    """MongoEngine Document for the 'conversations' collection."""

    conversation_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)
    title = StringField(default="New Chat", required=True)
    designer_id = StringField(default="Demo Designer", required=True)

    created_at = IntField(default=lambda: getCurrentEpochInUTC())
    updated_at = IntField(default=lambda: getCurrentEpochInUTC())

    message_count = IntField(default=0)
    image_count = IntField(default=0)

    # Meta settings
    meta = {
        "collection": "conversations",
        # Create an index for faster lookup by designer
        "indexes": [
            "conversation_id",
            "designer_id",
            "-updated_at"
        ],
        "auto_create_index": False,
    }

    @classmethod
    def from_document(cls: Type[Self], document: Dict[str, Any]) -> Self:
        """
        Instantiates a Conversation model instance from a raw PyMongo document dictionary.

        Args:
            document: A dictionary retrieved directly from a PyMongo query result.

        Returns:
            An instance of the Conversation class.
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

    def get_id(self) -> str:
        return str(self.conversation_id)

class ConversationImage(Document):
    image_id = StringField(unique=True, required=True)
    conversation_id = StringField(required=True)
    filename = StringField(required=True)
    original_url = StringField(required=True)
    expiry = IntField(default=None)
    thumbnail_small_url = StringField(default="")
    thumbnail_medium_url = StringField(default="")
    thumbnail_large_url = StringField(default="")
    description = StringField(default="")
    tags = ListField(default=[])
    colors = ListField(default=[])
    aspect_ratio = FloatField(default=None)
    uploaded_at = IntField(default=lambda: getCurrentEpochInUTC())

    meta = {
        "collection": "conversation_images",
        "indexes": [
            "conversation_id",
            "image_id",
            [("conversation_id", 1), ("uploaded_at", -1)]
        ],
        "auto_create_index": False,
    }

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
