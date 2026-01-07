from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Type, final

from mongoengine import Document, EmbeddedDocument
from mongoengine.fields import (
    DateTimeField,
    EmbeddedDocumentField,
    IntField,
    ListField,
    StringField,
)
from pydantic import BaseModel, Field
from typing_extensions import Self

from shared.utils.constants import ThumbnailSizes
from shared.utils.datetime import datetime_to_epoch, epoch_to_datetime, utc_now


@final
class ImageSourceType(Enum):
    COLLECTION = "COLLECTION"
    CONVERSATION = "CONVERSATION"
    MOODBOARD = "MOODBOARD"


class Thumbnail(EmbeddedDocument):
    size = StringField(
        required=True,
        choices=[ThumbnailSizes.SMALL, ThumbnailSizes.MEDIUM, ThumbnailSizes.LARGE],
    )
    url = StringField(required=True)


class Image(Document):
    image_id = StringField(unique=True, required=True)
    filename = StringField(required=True)
    original_url = StringField(required=True)
    expiry = IntField(default=None)
    thumbnails = ListField(EmbeddedDocumentField(Thumbnail), default=[])
    collection_ids = ListField(StringField(), default=[])
    uploaded_at = DateTimeField(default=utc_now)
    hash = StringField(default="")
    image_reference_count = IntField(default=0)

    meta = {
        "collection": "images",
        "indexes": [
            "collection_ids",
            "uploaded_at",
            [("conversation_id", 1), ("uploaded_at", -1)],
        ],
        "auto_create_index": False,
    }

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

    def to_response(self) -> "ImageResponse":
        return ImageResponse(
            image_id=self.image_id,
            filename=self.filename,
            original_url=self.original_url,
            expiry=self.expiry,
            thumbnails=self.thumbnails,
            collection_ids=self.collection_ids,
            uploaded_at=datetime_to_epoch(self.uploaded_at),
            hash=self.hash,
            image_reference_count=self.image_reference_count,
        )


@dataclass
class ImageMetadata:
    """
    A data class representing the metadata and storage details of an image item.
    """

    # Core Identifiers and URLs
    image_id: str = field()
    image_url: str = field(default="")

    # Descriptions and Categorization
    description: Optional[str] = field(default=None)
    detailed_description: str = field(default="")
    item_type: List[str] = field(default_factory=list)
    category: List[str] = field(default_factory=list)

    # Attributes for Style/Context
    tags: List[str] = field(default_factory=list)
    colors: List[Dict[str, str]] = field(default_factory=list)
    style: List[str] = field(default_factory=list)
    season: List[str] = field(default_factory=list)
    occasion: List[str] = field(default_factory=list)
    material: List[str] = field(default_factory=list)

    # Material
    primary_color: List[Dict[str, str]] = field(default_factory=list)
    shade: List[str] = field(default_factory=list)
    fabric: List[str] = field(default_factory=list)
    pattern: List[str] = field(default_factory=list)

    # Brands and Timestamps
    brand: List[str] = field(default_factory=list)
    designer_id: str = field(default="")
    conversation_id: List[str] = field(default_factory=list)
    collection_id: List[str] = field(default_factory=list)
    upload_timestamp: str = field(default="")
    filename: str = field(default="")

    # Image Binary Data (or pointers/blobs)
    original_blob: Optional[str] = field(default=None)
    thumbnails: List[Dict[str, str]] = field(default_factory=list)
    expiry: Optional[int] = field(default=None)

    hash: Optional[str] = field(default=None)

    @staticmethod
    def _stringify_list_field(value: List[str]) -> str:
        return ",".join(value) if value else ""

    def to_azure_search_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        list_fields = [
            "item_type",
            "category",
            "style",
            "season",
            "occasion",
            "material",
            "brand",
            "primary_color",
            "shade",
            "fabric",
            "pattern",
            "tags",
            "colors",
        ]
        for field in list_fields:
            d[field] = self._stringify_list_field(getattr(self, field))
        return d

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_image_model(self) -> Image:
        """
        Converts an ImageMetadata dataclass object into an Image MongoEngine Document.
        """

        # 1. Handle Timestamp Conversion (String ISO -> Int Epoch)
        # If metadata has no timestamp, the Image model default (current epoch) will take over if we pass None
        upload_epoch = None
        if self.upload_timestamp:
            try:
                # Assuming upload_timestamp is a standard ISO string or similar
                # You might need dateutil.parser.parse if the format is complex
                from datetime import datetime

                dt = datetime.fromisoformat(
                    self.upload_timestamp.replace("Z", "+00:00")
                )
                upload_epoch = int(dt.timestamp() * 1000)
            except (ValueError, TypeError):
                # Fallback: Let the Image model use its default lambda
                upload_epoch = None

        # 2. Handle Collection ID (Single -> List)
        # The DB model expects a list of IDs, but self might only carry the current one
        collection_ids_list = []
        if self.collection_id:
            collection_ids_list.append(self.collection_id)

        # 3. Create the Image Document
        image_doc = Image(
            image_id=self.image_id,
            filename=self.filename,
            original_url=self.image_url,
            thumbnails=self.thumbnails,
            collection_ids=collection_ids_list,
            expiry=self.expiry,
        )

        # Only set uploaded_at if we successfully parsed it, otherwise rely on default
        if upload_epoch:
            image_doc.uploaded_at = epoch_to_datetime(upload_epoch)

        return image_doc


@dataclass
class AiSearchImage:
    # Core Identifiers and URLs
    image_id: str

    # Descriptions and Categorization
    description: str
    detailed_description: str
    item_type: List[str]
    category: List[str]

    # Attributes for Style/Context
    tags: List[str]
    colors: List[Dict[str, str]]
    style: List[str]
    season: List[str]
    occasion: List[str]
    material: List[str]

    # Material
    primary_color: List[Dict[str, str]]
    shade: List[str]
    fabric: List[str]
    pattern: List[str]

    # Brands
    brand: List[str]
    conversation_id: List[str]
    collection_id: List[str]

    def get_id(self) -> str:
        return self.image_id

    def asDict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_search_result(cls, doc: Dict[str, Any]) -> "AiSearchImage":
        """
        Creates an AiSearchImage instance from a dictionary returned
        by Azure AI Search.
        """
        return cls(
            image_id=doc.get("image_id", ""),
            description=doc.get("description", ""),
            detailed_description=doc.get("detailed_description", ""),
            item_type=doc.get("item_type", []),
            category=doc.get("category", []),
            tags=doc.get("tags", []),
            colors=doc.get("colors", []),
            style=doc.get("style", []),
            season=doc.get("season", []),
            occasion=doc.get("occasion", []),
            material=doc.get("material", []),
            primary_color=doc.get("primary_color", []),
            shade=doc.get("shade", []),
            fabric=doc.get("fabric", []),
            pattern=doc.get("pattern", []),
            brand=doc.get("brand", []),
            conversation_id=doc.get("conversation_id", []),
            collection_id=doc.get("collection_id", []),
        )

    @classmethod
    def from_image_metadata(cls, metadata: "ImageMetadata") -> "AiSearchImage":
        """
        Creates an AiSearchImage instance from an ImageMetadata object.
        """
        return cls(
            image_id=metadata.image_id,
            description=metadata.description or "",
            detailed_description=metadata.detailed_description,
            item_type=metadata.item_type,
            category=metadata.category,
            tags=metadata.tags,
            colors=metadata.colors,
            style=metadata.style,
            season=metadata.season,
            occasion=metadata.occasion,
            material=metadata.material,
            primary_color=metadata.primary_color,
            shade=metadata.shade,
            fabric=metadata.fabric,
            pattern=metadata.pattern,
            brand=metadata.brand,
            conversation_id=metadata.conversation_id,
            collection_id=metadata.collection_id,
        )


@final
class BulkUploadStatus(Enum):
    SUCCESS = "success"
    FAILED = "failed"
    DUPLICATE = "duplicate"


@dataclass
class BulkImageUploadResult:
    filename: str
    status: BulkUploadStatus
    image: Optional[Image] = None
    message: Optional[str] = None

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BulkUploadResponse:
    total: int
    successful: int
    failed: int
    results: List[BulkImageUploadResult]
    message: str

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FilePayload:
    filename: str
    content: bytes
    content_type: str


class ImageResponse(BaseModel):
    image_id: str = Field(...)
    filename: str = Field(...)
    original_url: str = Field(...)
    expiry: Optional[int] = Field(None)
    thumbnails: List[Dict[str, str]] = Field(default_factory=list)
    collection_ids: List[str] = Field(default_factory=list)
    uploaded_at: int = Field(...)
    hash: Optional[str] = Field(None)
    image_reference_count: int = Field(0)
