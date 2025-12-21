from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Type, final

from mongoengine import Document
from mongoengine.fields import FloatField, IntField, ListField, StringField
from typing_extensions import Self

from utils.datetime import getCurrentEpochInUTC


@dataclass
class ImageProperties:
    """A data class representing basic properties of an image."""

    width: Optional[int] = None
    height: Optional[int] = None
    aspect_ratio: Optional[float] = None


class Image(Document):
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
    primary_color = StringField()
    shade = StringField()
    fabric = StringField()
    pattern = StringField()
    aspect_ratio = FloatField(default=None)
    collection_ids = ListField(StringField(), default=[])
    uploaded_at = IntField(default=lambda: getCurrentEpochInUTC())
    height = FloatField(default=None)
    width = FloatField(default=None)
    aspect_ratio = FloatField(default=None)
    hash = StringField(default="")
    # Provides whether the image is linked to a how many sources (eg. conversations, collections, moodboard, etc)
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
    colors: List[str] = field(default_factory=list)
    style: List[str] = field(default_factory=list)
    season: List[str] = field(default_factory=list)
    occasion: List[str] = field(default_factory=list)
    material: List[str] = field(default_factory=list)

    # Material
    primary_color: List[str] = field(default_factory=list)
    shade: List[str] = field(default_factory=list)
    fabric: List[str] = field(default_factory=list)
    pattern: List[str] = field(default_factory=list)

    # Brands and Timestamps
    brand: List[str] = field(default_factory=list)
    designer_id: str = field(default="")
    conversation_id: Optional[str] = field(default=None)
    collection_id: Optional[str] = field(default=None)
    upload_timestamp: str = field(default="")
    filename: str = field(default="")

    # Image Binary Data (or pointers/blobs)
    original_blob: Optional[str] = field(default=None)
    thumbnail_small: Optional[str] = field(default=None)
    thumbnail_medium: Optional[str] = field(default=None)
    thumbnail_large: Optional[str] = field(default=None)
    expiry: Optional[int] = field(default=None)

    # Image Properties
    aspect_ratio: Optional[float] = field(default=None)
    height: Optional[int] = field(default=None)
    width: Optional[int] = field(default=None)

    hash: Optional[str] = field(default=None)

    @classmethod
    def from_result_dict(cls, result: Dict[str, Any]) -> "ImageMetadata":
        """
        Constructs an ImageMetadata object from a raw dictionary result,
        performing necessary list parsing and type conversions.
        """

        return cls(
            image_id=result.get("image_id", ""),
            image_url=result.get("image_url", ""),
            description=result.get("description", ""),
            detailed_description=result.get("detailed_description", ""),
            item_type=cls._parse_list_field(result.get("item_type")),
            category=cls._parse_list_field(result.get("category")),
            primary_color=cls._parse_list_field(result.get("primary_color")),
            shade=cls._parse_list_field(result.get("shade")),
            fabric=cls._parse_list_field(result.get("fabric")),
            pattern=cls._parse_list_field(result.get("pattern")),
            # Parsing the comma-separated strings into lists
            tags=cls._parse_list_field(result.get("tags")),
            colors=cls._parse_list_field(result.get("colors")),
            style=cls._parse_list_field(result.get("style")),
            season=cls._parse_list_field(result.get("season")),
            occasion=cls._parse_list_field(result.get("occasion")),
            material=cls._parse_list_field(result.get("material")),
            brand=cls._parse_list_field(result.get("brand")),
            designer_id=result.get("designer_id", ""),
            conversation_id=result.get("conversation_id", ""),
            collection_id=result.get("collection_id", ""),
            upload_timestamp=result.get("upload_timestamp", ""),
            filename=result.get("filename", ""),
            # Assuming blob fields might be None or actual data (e.g., bytes)
            original_blob=result.get("original_blob", ""),
            thumbnail_small=result.get("thumbnail_small", ""),
            thumbnail_medium=result.get("thumbnail_medium", ""),
            thumbnail_large=result.get("thumbnail_large", ""),
        )

    @staticmethod
    def _parse_list_field(value: Any) -> List[str]:
        if isinstance(value, str):
            return [t.strip() for t in value.split(",") if t.strip()]
        return []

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
            thumbnail_small_url=self.thumbnail_small or "",
            thumbnail_medium_url=self.thumbnail_medium or "",
            thumbnail_large_url=self.thumbnail_large or "",
            description=self.description or "",
            tags=self.tags,
            colors=self.colors,
            primary_color=self.primary_color,
            shade=self.shade,
            fabric=self.fabric,
            pattern=self.pattern,
            collection_ids=collection_ids_list,
            aspect_ratio=self.aspect_ratio,
            expiry=self.expiry,
            height=self.height,
            width=self.width,
        )

        # Only set uploaded_at if we successfully parsed it, otherwise rely on default
        if upload_epoch:
            image_doc.uploaded_at = upload_epoch

        return image_doc


@dataclass
class AiSearchImage:
    # Core Identifiers and URLs
    image_id: str

    # Descriptions and Categorization
    description: str
    detailed_description: str
    item_type: str
    category: str

    # Attributes for Style/Context
    tags: str
    colors: str
    style: str
    season: str
    occasion: str
    material: str

    # Material
    primary_color: str
    shade: str
    fabric: str
    pattern: str

    # Brands
    brand: str
    conversation_id: Optional[str]
    collection_id: Optional[str]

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
            item_type=doc.get("item_type", ""),
            category=doc.get("category", ""),
            tags=doc.get("tags", ""),
            colors=doc.get("colors", ""),
            style=doc.get("style", ""),
            season=doc.get("season", ""),
            occasion=doc.get("occasion", ""),
            material=doc.get("material", ""),
            primary_color=doc.get("primary_color", ""),
            shade=doc.get("shade", ""),
            fabric=doc.get("fabric", ""),
            pattern=doc.get("pattern", ""),
            brand=doc.get("brand", ""),
            conversation_id=doc.get("conversation_id"),
            collection_id=doc.get("collection_id"),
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
            item_type=ImageMetadata._stringify_list_field(metadata.item_type),
            category=ImageMetadata._stringify_list_field(metadata.category),
            tags=ImageMetadata._stringify_list_field(metadata.tags),
            colors=ImageMetadata._stringify_list_field(metadata.colors),
            style=ImageMetadata._stringify_list_field(metadata.style),
            season=ImageMetadata._stringify_list_field(metadata.season),
            occasion=ImageMetadata._stringify_list_field(metadata.occasion),
            material=ImageMetadata._stringify_list_field(metadata.material),
            primary_color=ImageMetadata._stringify_list_field(metadata.primary_color),
            shade=ImageMetadata._stringify_list_field(metadata.shade),
            fabric=ImageMetadata._stringify_list_field(metadata.fabric),
            pattern=ImageMetadata._stringify_list_field(metadata.pattern),
            brand=ImageMetadata._stringify_list_field(metadata.brand),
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
