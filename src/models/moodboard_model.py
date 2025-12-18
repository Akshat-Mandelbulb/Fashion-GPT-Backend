import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Type

from mongoengine import Document, EmbeddedDocument
from mongoengine.fields import (
    DateTimeField,
    DictField,
    EmbeddedDocumentListField,
    IntField,
    StringField,
    UUIDField,
)
from pydantic import BaseModel
from typing_extensions import Self


class MoodboardImage(EmbeddedDocument):
    image_id = StringField(required=True)
    position_x = IntField(default=0)
    position_y = IntField(default=0)
    width = IntField(default=200)
    height = IntField(default=200)
    annotations = StringField(null=True)


class Moodboard(Document):
    moodboard_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)
    name = StringField(required=True, default="Moodboard")
    conversation_id = StringField(null=True)
    collection_id = StringField(null=True)

    # Store JSON data as DictFields for flexibility
    palette_json = DictField()
    style_summary_json = DictField()
    layout_json = DictField()
    aesthetic_summary = StringField()

    generated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    images = EmbeddedDocumentListField(MoodboardImage)

    meta = {
        "collection": "moodboards",
        "indexes": [
            "conversation_id",
            "collection_id",
        ],
        "auto_create_index": False,
    }

    @classmethod
    def from_document(cls: Type[Self], document: Dict[str, Any]) -> Self:
        if "_id" in document:
            document.pop("_id")
        return cls(**document)

    def model_to_dict(self) -> Dict[str, Any]:
        bson_data = self.to_mongo()
        data_dict = bson_data.to_dict()
        if "_id" in data_dict:
            del data_dict["_id"]
        return data_dict

    def get_id(self) -> str:
        return str(self.moodboard_id)


# Pydantic Schemas


class MoodboardRequest(BaseModel):
    name: Optional[str] = "Moodboard"
    conversation_id: Optional[str] = None
    collection_id: Optional[str] = None


class MoodboardImageResponse(BaseModel):
    image_id: str
    url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    description: Optional[str] = None
    tags: List[str] = []
    colors: List[str] = []
    position_x: int
    position_y: int
    width: int
    height: int
    primary_color: Optional[str] = None
    fabric: Optional[str] = None
    pattern: Optional[str] = None
    aspect_ratio: Optional[float] = None


class MoodboardResponse(BaseModel):
    moodboard_id: str
    name: str
    color_palette: Dict
    style_summary: Dict
    aesthetic_summary: Optional[str] = None
    layout: Dict
    images: List[Dict[str, Any]]
    total_images: int
    generated_at: datetime
    conversation_id: Optional[str] = None
    collection_id: Optional[str] = None
