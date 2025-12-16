from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Optional, Type

from mongoengine import Document
from mongoengine.fields import FloatField, IntField, ListField, StringField
from typing_extensions import Self

from utils.datetime import getCurrentEpochInUTC

from .analysis_model import FashionAnalysisResult


class Image(Document):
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
    primary_color = StringField()
    shade = StringField()
    fabric = StringField()
    pattern = StringField()
    aspect_ratio = FloatField(default=None)
    collection_ids = ListField(StringField(), default=[])
    uploaded_at = IntField(default=lambda: getCurrentEpochInUTC())

    meta = {
        "collection": "images",
        "indexes": [
            "conversation_id",
            "image_id",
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


@dataclass
class ImageMetadata:
    """
    A data class representing the metadata and storage details of an image item.
    """

    # Core Identifiers and URLs
    image_id: Optional[str] = field(default=None)
    image_url: str = field(default="")

    # Descriptions and Categorization
    description: Optional[str] = field(default=None)
    detailed_description: str = field(default="")
    item_type: str = field(default="")
    category: str = field(default="")

    # Attributes for Style/Context
    tags: List[str] = field(default_factory=list)  # List of extracted tags
    colors: List[str] = field(default_factory=list)  # List of extracted colors
    style: str = field(default="")
    season: str = field(default="")
    occasion: str = field(default="")
    material: str = field(default="")

    # Material
    primary_color: str = field(default="")
    shade: str = field(default="")
    fabric: str = field(default="")
    pattern: str = field(default="")

    # Brands and Timestamps
    brand: str = field(default="")
    designer_id: str = field(default="")
    conversation_id: Optional[str] = field(default=None)  # New Field
    collection_id: Optional[str] = field(default=None)  # New Field
    upload_timestamp: str = field(default="")
    filename: str = field(default="")

    # Image Binary Data (or pointers/blobs)
    original_blob: Optional[str] = field(default=None)
    thumbnail_small: Optional[str] = field(default=None)
    thumbnail_medium: Optional[str] = field(default=None)
    thumbnail_large: Optional[str] = field(default=None)

    # --- Utility Method to Create Instance from Raw Dictionary ---

    @classmethod
    def from_result_dict(cls, result: Dict[str, Any]) -> "ImageMetadata":
        """
        Constructs an ImageMetadata object from a raw dictionary result,
        performing necessary list parsing and type conversions.
        """

        # Helper function to safely split and clean string fields into lists
        def _parse_list_field(field_name: str) -> List[str]:
            value = result.get(field_name, "")
            if isinstance(value, str):
                return [t.strip() for t in value.split(",") if t.strip()]
            return []  # Return empty list if not a string

        return cls(
            image_id=result.get("image_id"),
            image_url=result.get("image_url", ""),
            description=result.get("description"),
            detailed_description=result.get("detailed_description", ""),
            item_type=result.get("item_type", ""),
            category=result.get("category", ""),
            # Parsing the comma-separated strings into lists
            tags=_parse_list_field("tags"),
            colors=_parse_list_field("colors"),
            style=result.get("style", ""),
            season=result.get("season", ""),
            occasion=result.get("occasion", ""),
            material=result.get("material", ""),
            brand=result.get("brand", ""),
            designer_id=result.get("designer_id", ""),
            conversation_id=result.get("conversation_id", ""),
            collection_id=result.get("collection_id", ""),
            upload_timestamp=result.get("upload_timestamp", ""),
            filename=result.get("filename", ""),
            # Assuming blob fields might be None or actual data (e.g., bytes)
            original_blob=result.get("original_blob"),
            thumbnail_small=result.get("thumbnail_small"),
            thumbnail_medium=result.get("thumbnail_medium"),
            thumbnail_large=result.get("thumbnail_large"),
        )

    def model_to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Convert lists to comma-separated strings for Azure Search
        d["tags"] = ",".join(self.tags) if self.tags else ""
        d["colors"] = ",".join(self.colors) if self.colors else ""
        return d


@dataclass
class ExtraImageMetadata:
    aspect_ratio: Optional[float] = field(default=None)
    expiry: Optional[int] = field(default=None)


@dataclass
class ImageUploadResponse:
    image_id: str
    original_url: str
    thumbnail_urls: Dict[str, str]
    analysis: FashionAnalysisResult
    message: str
    extra_metadata: Optional[ExtraImageMetadata] = None

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BulkImageUploadResult:
    filename: str
    status: Literal["success", "failed"]
    image_id: Optional[str] = None
    message: Optional[str] = None
    thumbnail_url: Optional[str] = None
    extra_metadata: Optional[ExtraImageMetadata] = None

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def model_to_dict_for_response(self) -> Dict[str, Any]:
        response = {
            "filename": self.filename,
            "image_id": self.image_id,
            "thumbnail_url": self.thumbnail_url,
        }

        if self.extra_metadata is not None:
            response.update(asdict(self.extra_metadata))

        return response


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
class ConversationImagesUploadRequest:
    conversation_id: str

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConversationImagesUploadResponse:
    conversation_id: str
    total: int
    successful: int
    failed: int
    results: List[BulkImageUploadResult]
    message: str

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ImageResponse:
    image_id: str
    url: str
    expiry: int
    aspect_ratio: Optional[float]

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)
