import uuid
from enum import Enum
from typing import Any, Dict, List, Optional, Type, final

from mongoengine import Document
from mongoengine.fields import (
    DateTimeField,
    EnumField,
    IntField,
    ListField,
    StringField,
    UUIDField,
)
from pydantic import BaseModel, Field
from typing_extensions import Self

from modules.chat.agents.base_agent import AgentType
from modules.images.models.image_model import Image, ImageResponse
from shared.utils.datetime import datetime_to_epoch, utc_now
from shared.utils.mongo_utils import MongoCollections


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
    images = ListField(StringField())
    created_at = DateTimeField(default=utc_now)
    tokens_used = IntField()
    agent_type = EnumField(AgentType, required=True)

    # Meta settings
    meta = {
        "collection": MongoCollections.MESSAGES.value,
        "indexes": [
            [("conversation_id", 1), ("created_at", 1)],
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

    def get_id(self):
        return str(self.message_id)

    def to_response(self, images: List[Image] = []) -> "MessageResponse":
        return MessageResponse(
            message_id=str(self.message_id),
            conversation_id=self.conversation_id,
            role=self.role.value,
            text=self.text,
            images=[img.to_response() for img in images],
            created_at=datetime_to_epoch(self.created_at) if self.created_at else 0,
        )


class MessageResponse(BaseModel):
    message_id: str = Field(...)
    conversation_id: str = Field(...)
    role: str = Field(...)
    text: str = Field(...)
    images: List[ImageResponse] = Field(...)
    created_at: int = Field(...)
