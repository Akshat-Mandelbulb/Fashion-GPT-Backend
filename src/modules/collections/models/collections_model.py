import uuid
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document
from mongoengine.fields import BooleanField, IntField, StringField, UUIDField
from pydantic import BaseModel, Field
from typing_extensions import Self

from shared.utils.datetime import getCurrentEpochInUTC


class Collection(Document):
    collection_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)
    name = StringField(required=True)
    user_id = StringField(required=True)
    is_shared = BooleanField(default=False)
    created_at = IntField(default=lambda: getCurrentEpochInUTC())
    updated_at = IntField(default=lambda: getCurrentEpochInUTC())
    image_count = IntField(default=0)
    is_custom_cover_image = BooleanField(default=False)
    cover_image_id = StringField(required=False, default=None, null=True)
    description = StringField(null=True)

    meta = {
        "collection": "collections",
        "indexes": [
            "user_id",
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

    def get_id(self) -> str:
        return str(self.collection_id)


class CreateCollectionRequest(BaseModel):
    name: str = Field(..., max_length=50, description="Name of the collection")
    userId: str = Field(..., description="ID of the user owning the collection")
    description: Optional[str] = Field(None, max_length=300)

    class Config:
        populate_by_name = True


class CollectionResponse(BaseModel):
    collection_id: str
    name: str
    user_id: str
    is_shared: bool
    created_at: int
    updated_at: int
    image_count: int
    description: Optional[str] = None
    cover_image: Optional[Dict[str, Any]] = None


class ManageCollectionImageRequest(BaseModel):
    imageId: str = Field(..., description="ID of the image to manage")
    collectionIdsToAdd: List[str] = Field(
        default=[], description="List of collection IDs to add the image to"
    )
    collectionIdsToRemove: List[str] = Field(
        default=[], description="List of collection IDs to remove the image from"
    )
