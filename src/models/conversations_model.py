import uuid as uuid_lib
from datetime import datetime
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document
from mongoengine.fields import FloatField, IntField, ListField, StringField
from pydantic import BaseModel, Field
from typing_extensions import Self


class Conversation(Document):
    """MongoEngine Document for the 'conversations' collection."""

    _id = StringField(primary_key=True, default=lambda: str(uuid_lib.uuid4()))

    title = StringField(default="New Chat", required=True)

    # Store the designer who owns/initiated the chat
    designer_id = StringField(default="Demo Designer", required=True)

    created_at = IntField(default=lambda: int(datetime.now().timestamp() * 1000))
    updated_at = IntField(default=lambda: int(datetime.now().timestamp() * 1000))

    message_count = IntField(default=0)
    image_count = IntField(default=0)

    # Meta settings
    meta = {
        "collection": "conversations",
        # Create an index for faster lookup by designer
        "indexes": [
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

    def save(self, *args, **kwargs):
        """Update the updated_at timestamp on every save."""
        self.updated_at = int(datetime.now().timestamp() * 1000)
        return super(Conversation, self).save(*args, **kwargs)


class ConversationImage(Document):
    _id = StringField(primary_key=True, default=lambda: str(uuid_lib.uuid4()))
    conversation_id = StringField(required=True)
    image_id = StringField(unique=True, required=True)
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
    uploaded_at = IntField(default=lambda: int(datetime.now().timestamp()) * 1000)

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
