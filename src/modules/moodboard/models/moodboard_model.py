import uuid
from enum import Enum
from typing import Any, Dict, Type, final

from mongoengine import Document, EmbeddedDocument
from mongoengine.fields import (
    DateTimeField,
    EmbeddedDocumentField,
    EnumField,
    IntField,
    ListField,
    StringField,
    UUIDField,
)
from pydantic import BaseModel, Field
from typing_extensions import Self

from shared.utils.datetime import datetime_to_epoch, utc_now
from shared.utils.mongo_utils import MongoCollections


@final
class MoodboardReferenceType(Enum):
    COLLECTION = "COLLECTION"
    CONVERSATION = "CONVERSATION"


class Color(EmbeddedDocument):
    hex = StringField()
    name = StringField()


class ColorPalette(EmbeddedDocument):
    dominant_colors = ListField(EmbeddedDocumentField(Color), default=[])
    primary_colors = ListField(EmbeddedDocumentField(Color), default=[])
    shades = ListField(StringField(), default=[])
    color_distribution = ListField(StringField(), default=[])


class Styles(EmbeddedDocument):
    dominant_styles = ListField(StringField(), default=[])
    fabrics = ListField(StringField(), default=[])
    patterns = ListField(StringField(), default=[])
    occasions = ListField(StringField(), default=[])
    total_items = IntField(default=0)


class Moodboard(Document):
    moodboard_id = UUIDField(default=uuid.uuid4, binary=False, unique=True)
    name = StringField(required=True)
    reference_id = StringField(required=True)
    reference_type = EnumField(MoodboardReferenceType, required=True)
    color_palette = EmbeddedDocumentField(ColorPalette, required=True)
    styles = EmbeddedDocumentField(Styles, required=True)
    aesthetics = StringField()
    hash = StringField(default=None)
    created_at = DateTimeField(default=lambda: utc_now())
    updated_at = DateTimeField(default=lambda: utc_now())

    meta = {
        "collection": MongoCollections.MOODBOARD.value,
        "indexes": [
            "reference_id",
            "reference_type",
        ],
        "auto_create_index": False,
    }

    def get_id(self) -> str:
        return str(self.moodboard_id)

    def model_to_dict(self) -> Dict[str, Any]:
        bson_data = self.to_mongo()
        data_dict = bson_data.to_dict()
        if "_id" in data_dict:
            del data_dict["_id"]
        return data_dict

    @classmethod
    def from_document(cls: Type[Self], document: Dict[str, Any]) -> Self:
        if "_id" in document:
            document.pop("_id")
        return cls(**document)

    def to_response(self) -> "ResponseMoodboard":
        return ResponseMoodboard(
            moodboard_id=self.get_id(),
            name=self.name,
            reference_id=self.reference_id,
            reference_type=self.reference_type.value,
            color_palette=self.color_palette.to_mongo().to_dict(),
            styles=self.styles.to_mongo().to_dict(),
            aesthetics=self.aesthetics if self.aesthetics else "",
            created_at=datetime_to_epoch(self.created_at),
            updated_at=datetime_to_epoch(self.updated_at),
        )


class MoodboardRequest(BaseModel):
    referenceId: str
    referenceType: MoodboardReferenceType


class ResponseMoodboard(BaseModel):
    moodboard_id: str = Field(...)
    name: str = Field(...)
    reference_id: str = Field(...)
    reference_type: str = Field(...)
    color_palette: dict[str, Any] = Field(...)
    styles: dict[str, Any] = Field(...)
    aesthetics: str = Field(...)
    created_at: int = Field(...)
    updated_at: int = Field(...)
