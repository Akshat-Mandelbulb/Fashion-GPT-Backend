import uuid
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document
from mongoengine.fields import (
    BooleanField,
    DateTimeField,
    IntField,
    StringField,
    UUIDField,
)
from pydantic import BaseModel, Field
from typing_extensions import Self

from shared.utils.datetime import datetime_to_epoch, utc_now
from shared.utils.mongo_utils import MongoCollections


class Conversation(Document):
    """MongoEngine Document for the 'conversations' collection."""

    conversation_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)
    title = StringField(default="New Chat", required=True)
    designer_id = StringField(default="Demo Designer", required=True)

    created_at = DateTimeField(default=utc_now)
    updated_at = DateTimeField(default=utc_now)

    message_count = IntField(default=0)
    image_count = IntField(default=0)

    context_summary = StringField(required=False, null=True)
    is_deleted = BooleanField()

    # Meta settings
    meta = {
        "collection": MongoCollections.CONVERSATIONS.value,
        "indexes": ["designer_id", "-updated_at"],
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

    def get_id(self) -> str:
        return str(self.conversation_id)

    def to_response(self) -> "ConversationResponse":
        return ConversationResponse(
            conversation_id=self.get_id(),
            title=self.title,
            designer_id=self.designer_id,
            created_at=datetime_to_epoch(self.created_at),
            updated_at=datetime_to_epoch(self.updated_at),
            message_count=self.message_count,
            image_count=self.image_count,
        )


class ConversationResponse(BaseModel):
    conversation_id: str = Field(...)
    title: str = Field(...)
    designer_id: str = Field(...)
    created_at: int = Field(...)
    updated_at: int = Field(...)
    message_count: int = Field(...)
    image_count: int = Field(...)
