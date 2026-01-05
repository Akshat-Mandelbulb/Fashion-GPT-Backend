import uuid
from enum import Enum
from typing import Any, Dict, Type, final

from mongoengine import Document, EmbeddedDocument
from mongoengine.fields import (
    EmbeddedDocumentField,
    EnumField,
    IntField,
    ListField,
    StringField,
    UUIDField,
)
from pydantic import BaseModel
from typing_extensions import Self

from shared.utils.datetime import getCurrentEpochInUTC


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
    color_palette = EmbeddedDocumentField(ColorPalette)
    styles = EmbeddedDocumentField(Styles)
    aesthetics = StringField()
    hash = StringField(default=None)
    created_at = IntField(default=lambda: getCurrentEpochInUTC())
    updated_at = IntField(default=lambda: getCurrentEpochInUTC())

    meta = {
        "collection": "moodboards",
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


class MoodboardRequest(BaseModel):
    referenceId: str
    referenceType: MoodboardReferenceType
