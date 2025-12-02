import uuid as uuid_lib
from datetime import datetime
from typing import List, Optional

from mongoengine import Document
from mongoengine.fields import IntField, StringField
from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    """Input model for creating a new conversation."""

    # Optional title with a default value
    title: Optional[str] = Field(default="New Chat")

    # Designer ID is required for creation
    designerId: str = Field(
        default="Demo Designer",
        description="The ID of the designer/user associated with this conversation.",
    )


class Conversation(Document):
    """MongoEngine Document for the 'conversations' collection."""

    id = StringField(primary_key=True, default=lambda: str(uuid_lib.uuid4()))

    title = StringField(default="New Chat", required=True)

    # Store the designer who owns/initiated the chat
    designerId = StringField(required=True)

    createdAt = IntField(default=int(datetime.now().timestamp()))
    updatedAt = IntField(default=int(datetime.now().timestamp()))

    # Meta settings
    meta = {
        "collection": "conversations",
        # Create an index for faster lookup by designer
        "indexes": ["_id", "designerId"],
    }

    def toDict(self, ignoreKeys: Optional[List[str]] = []):
        """Convert the MongoEngine Document to a dictionary."""
        # 1. Convert the MongoEngine Document instance to a BSON-aware dictionary (SON).
        bson_data = self.to_mongo()

        # 2. Convert the BSON dictionary to a standard Python dictionary.
        #    This is necessary for final JSON serialization.
        #    We use to_dict() here, which is safer than casting dict(bson_data).
        data_dict = bson_data.to_dict()

        # 3. Add the 'id' field, converting the BSON '_id' to a string.
        #    This is standard practice for APIs.
        if "_id" in data_dict:
            data_dict["id"] = str(data_dict.pop("_id"))

        # 4. Handle the ignoreKeys list.
        if ignoreKeys:
            for key in ignoreKeys:
                # We check both the standard field name and the new 'id' field
                if key in data_dict:
                    del data_dict[key]
                elif key == "id" and "id" in data_dict:
                    del data_dict["id"]

        return data_dict

    def save(self, *args, **kwargs):
        """Update the updatedAt timestamp on every save."""
        self.updatedAt = int(datetime.now().timestamp())
        return super(Conversation, self).save(*args, **kwargs)
