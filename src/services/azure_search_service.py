import logging
from typing import Any, Dict, List, Optional

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchableField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
)

from config import Config
from models.image_model import ImageMetadata
from utils.decorators import time_execution

logger = logging.getLogger(__name__)


class AzureSearchService:
    def __init__(self):
        if not Config.AZURE_SEARCH_ENDPOINT or not Config.AZURE_SEARCH_ADMIN_KEY:
            logger.warning(
                "Azure Search configuration missing. Search service will be disabled."
            )
            self.is_configured = False
            return

        self.is_configured = True
        self.credential = AzureKeyCredential(Config.AZURE_SEARCH_ADMIN_KEY)
        self.index_client = SearchIndexClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT, credential=self.credential
        )

        self.current_index_name = Config.AZURE_SEARCH_INDEX_NAME

        self._ensure_index_exists(self.current_index_name)

        self.search_client = SearchClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT,
            index_name=self.current_index_name,
            credential=self.credential,
        )

    def _ensure_index_exists(self, index_name: str):
        """Create search index if it doesn't exist or recreate if flag is set"""
        if not self.is_configured:
            return

        try:
            existing_indexes = [
                index.name for index in self.index_client.list_indexes()
            ]

            if index_name in existing_indexes:
                if (
                    Config.AZURE_SEARCH_RECREATE_INDEX
                    and index_name == Config.AZURE_SEARCH_INDEX_NAME
                ):
                    logger.info(f"Recreating index: {index_name}")
                    self.index_client.delete_index(index_name)
                    self.create_index(index_name)
            else:
                logger.info(f"Creating index: {index_name}")
                self.create_index(index_name)
        except Exception as e:
            logger.error(f"Error ensuring index exists: {str(e)}", exc_info=True)
            raise e

    def create_index(self, index_name: str):
        """Create the fashion search index with rich metadata fields"""
        if not self.is_configured:
            return

        try:
            fields = [
                SimpleField(name="image_id", type=SearchFieldDataType.String, key=True),
                SimpleField(name="image_url", type=SearchFieldDataType.String),
                SearchableField(
                    name="description", type=SearchFieldDataType.String, searchable=True
                ),
                SearchableField(
                    name="detailed_description",
                    type=SearchFieldDataType.String,
                    searchable=True,
                ),
                SearchableField(
                    name="item_type",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="category",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="colors",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="style",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="season",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="occasion",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="material",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="brand",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchableField(
                    name="tags", type=SearchFieldDataType.String, searchable=True
                ),
                SearchableField(
                    name="primary_color",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                ),
                SearchableField(
                    name="shade",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                ),
                SearchableField(
                    name="fabric",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                ),
                SearchableField(
                    name="pattern",
                    type=SearchFieldDataType.String,
                    searchable=True,
                    filterable=True,
                ),
                # NEW FIELD: Used to filter documents specific to a conversation
                SimpleField(
                    name="conversation_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="collection_id",
                    type=SearchFieldDataType.String,
                    filterable=True,
                ),
                SimpleField(
                    name="designer_id", type=SearchFieldDataType.String, filterable=True
                ),
                SimpleField(
                    name="upload_timestamp",
                    type=SearchFieldDataType.DateTimeOffset,
                    filterable=True,
                    sortable=True,
                ),
                SimpleField(
                    name="filename", type=SearchFieldDataType.String, filterable=True
                ),
                SimpleField(name="original_blob", type=SearchFieldDataType.String),
                SimpleField(name="thumbnail_small", type=SearchFieldDataType.String),
                SimpleField(name="thumbnail_medium", type=SearchFieldDataType.String),
                SimpleField(name="thumbnail_large", type=SearchFieldDataType.String),
            ]

            index = SearchIndex(name=index_name, fields=fields)

            self.index_client.create_index(index)
            logger.info(f"Index {index_name} created successfully.")
        except Exception as e:
            logger.error(f"Error creating index {index_name}: {str(e)}", exc_info=True)
            raise e

    @time_execution
    def index_document(self, document: ImageMetadata):
        """Index a fashion item document"""
        if not self.is_configured:
            return

        try:
            self.search_client.upload_documents(documents=[document.model_to_dict()])
            logger.info(f"Indexed document: {document.image_id}")
        except Exception as e:
            logger.error(f"Error indexing document: {str(e)}", exc_info=True)
            raise e

    @time_execution
    def search(
        self,
        query_text: str,
        designer_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Perform keyword/text search on fashion items, optionally filtered by conversation or designer ID.
        """
        if not self.is_configured:
            return []

        try:
            filters = []
            if designer_id:
                filters.append(f"designer_id eq '{designer_id}'")
            if conversation_id:
                filters.append(f"conversation_id eq '{conversation_id}'")
            if collection_id:
                filters.append(f"collection_id eq '{collection_id}'")

            search_filter = " and ".join(filters) if filters else None

            logger.info(f"Searching for '{query_text}' with filter: {search_filter}")

            results = self.search_client.search(
                search_text=query_text if query_text else "*",
                filter=search_filter,
                top=top_k,
                include_total_count=True,
            )

            documents = []
            for result in results:
                doc = {
                    "image_id": result.get("image_id"),
                    "image_url": result.get("image_url", ""),
                    "description": result.get("description"),
                    "detailed_description": result.get("detailed_description", ""),
                    "item_type": result.get("item_type", ""),
                    "category": result.get("category", ""),
                    "tags": [
                        t.strip()
                        for t in result.get("tags", "").split(",")
                        if t.strip()
                    ],
                    "colors": [
                        c.strip()
                        for c in result.get("colors", "").split(",")
                        if c.strip()
                    ],
                    "primary_color": result.get("primary_color", ""),
                    "shade": result.get("shade", ""),
                    "fabric": result.get("fabric", ""),
                    "pattern": result.get("pattern", ""),
                    "style": result.get("style", ""),
                    "season": result.get("season", ""),
                    "occasion": result.get("occasion", ""),
                    "material": result.get("material", ""),
                    "brand": result.get("brand", ""),
                    "designer_id": result.get("designer_id", ""),
                    "conversation_id": result.get("conversation_id", ""),
                    "collection_id": result.get("collection_id", ""),
                    "upload_timestamp": result.get("upload_timestamp", ""),
                    "filename": result.get("filename", ""),
                    "original_blob": result.get("original_blob"),
                    "thumbnail_small": result.get("thumbnail_small"),
                    "thumbnail_medium": result.get("thumbnail_medium"),
                    "thumbnail_large": result.get("thumbnail_large"),
                    "score": result.get("@search.score", 0),
                }

                documents.append(doc)

            logger.info(f"Found {len(documents)} results.")
            return documents
        except Exception as e:
            logger.error(f"Error searching documents: {str(e)}", exc_info=True)
            raise e

    def get_color_palette(
        self, conversation_id: Optional[str] = None, collection_id: Optional[str] = None
    ) -> Dict:
        """Extract color palette from images in a conversation or collection"""
        try:
            results = self.search(
                query_text="*",
                conversation_id=conversation_id,
                collection_id=collection_id,
                top_k=100,
            )

            color_counts: Dict[str, int] = {}
            primary_colors: Dict[str, int] = {}
            shades: Dict[str, int] = {}

            for doc in results:
                for color in doc.get("colors", []):
                    color_counts[color] = color_counts.get(color, 0) + 1

                primary = doc.get("primary_color", "")
                if primary:
                    primary_colors[primary] = primary_colors.get(primary, 0) + 1

                shade = doc.get("shade", "")
                if shade:
                    shades[shade] = shades.get(shade, 0) + 1

            sorted_colors = sorted(
                color_counts.items(), key=lambda x: x[1], reverse=True
            )[:10]
            sorted_primary = sorted(
                primary_colors.items(), key=lambda x: x[1], reverse=True
            )[:5]
            sorted_shades = sorted(shades.items(), key=lambda x: x[1], reverse=True)[:5]

            return {
                "dominant_colors": [c[0] for c in sorted_colors],
                "primary_colors": [c[0] for c in sorted_primary],
                "shades": [s[0] for s in sorted_shades],
                "color_distribution": dict(sorted_colors),
            }
        except Exception as e:
            logger.error(f"Error extracting color palette: {str(e)}")
            return {
                "dominant_colors": [],
                "primary_colors": [],
                "shades": [],
                "color_distribution": {},
            }

    def get_style_summary(
        self, conversation_id: Optional[str] = None, collection_id: Optional[str] = None
    ) -> Dict:
        """Extract style summary from images"""
        try:
            results = self.search(
                query_text="*",
                conversation_id=conversation_id,
                collection_id=collection_id,
                top_k=100,
            )

            styles: Dict[str, int] = {}
            fabrics: Dict[str, int] = {}
            patterns: Dict[str, int] = {}
            occasions: Dict[str, int] = {}

            for doc in results:
                style = doc.get("style", "")
                if style:
                    styles[style] = styles.get(style, 0) + 1

                fabric = doc.get("fabric", "") or doc.get("material", "")
                if fabric:
                    fabrics[fabric] = fabrics.get(fabric, 0) + 1

                pattern = doc.get("pattern", "")
                if pattern:
                    patterns[pattern] = patterns.get(pattern, 0) + 1

                occasion = doc.get("occasion", "")
                if occasion:
                    occasions[occasion] = occasions.get(occasion, 0) + 1

            return {
                "dominant_styles": sorted(
                    styles.items(), key=lambda x: x[1], reverse=True
                )[:5],
                "fabrics": sorted(fabrics.items(), key=lambda x: x[1], reverse=True)[
                    :5
                ],
                "patterns": sorted(patterns.items(), key=lambda x: x[1], reverse=True)[
                    :5
                ],
                "occasions": sorted(
                    occasions.items(), key=lambda x: x[1], reverse=True
                )[:5],
                "total_items": len(results),
            }
        except Exception as e:
            logger.error(f"Error extracting style summary: {str(e)}")
            return {
                "dominant_styles": [],
                "fabrics": [],
                "patterns": [],
                "occasions": [],
                "total_items": 0,
            }

    def get_collection_analytics(
        self, conversation_id: Optional[str] = None, collection_id: Optional[str] = None
    ) -> Dict:
        """Extract comprehensive analytics for moodboard enhancement"""
        try:
            results = self.search(
                query_text="*",
                conversation_id=conversation_id,
                collection_id=collection_id,
                top_k=100,
            )

            item_types: Dict[str, int] = {}
            categories: Dict[str, int] = {}
            seasons: Dict[str, int] = {}
            silhouettes: List[str] = []
            all_tags: Dict[str, int] = {}
            descriptions: List[str] = []

            for doc in results:
                item_type = doc.get("item_type", "")
                if item_type:
                    item_types[item_type] = item_types.get(item_type, 0) + 1

                category = doc.get("category", "")
                if category:
                    categories[category] = categories.get(category, 0) + 1

                season = doc.get("season", "")
                if season:
                    seasons[season] = seasons.get(season, 0) + 1

                description = doc.get("description", "") or doc.get(
                    "detailed_description", ""
                )
                if description:
                    descriptions.append(description)
                    silhouette_words = [
                        "oversized",
                        "fitted",
                        "slim",
                        "relaxed",
                        "tailored",
                        "cropped",
                        "loose",
                        "structured",
                        "boxy",
                        "flared",
                        "a-line",
                        "straight",
                    ]
                    for word in silhouette_words:
                        if word.lower() in description.lower():
                            silhouettes.append(word.capitalize())

                tags = doc.get("tags", [])
                if isinstance(tags, str):
                    tags = [t.strip() for t in tags.split(",") if t.strip()]
                for tag in tags:
                    all_tags[tag] = all_tags.get(tag, 0) + 1

            sorted_types = sorted(item_types.items(), key=lambda x: x[1], reverse=True)[
                :5
            ]
            sorted_categories = sorted(
                categories.items(), key=lambda x: x[1], reverse=True
            )[:5]
            sorted_seasons = sorted(seasons.items(), key=lambda x: x[1], reverse=True)[
                :3
            ]
            sorted_tags = sorted(all_tags.items(), key=lambda x: x[1], reverse=True)[
                :10
            ]
            unique_silhouettes = list(set(silhouettes))[:5]

            return {
                "item_types": sorted_types,
                "categories": sorted_categories,
                "seasons": sorted_seasons,
                "silhouettes": unique_silhouettes,
                "top_tags": sorted_tags,
                "total_items": len(results),
                "descriptions": descriptions[:5],
            }
        except Exception as e:
            logger.error(f"Error extracting collection analytics: {str(e)}")
            return {
                "item_types": [],
                "categories": [],
                "seasons": [],
                "silhouettes": [],
                "top_tags": [],
                "total_items": 0,
                "descriptions": [],
            }

    @time_execution
    def delete_document(self, image_id: str):
        """Delete a document from the index"""
        if not self.is_configured:
            return

        try:
            self.search_client.delete_documents(documents=[{"image_id": image_id}])
            logger.info(f"Deleted document: {image_id}")
        except Exception as e:
            logger.error(f"Error deleting document {image_id}: {str(e)}", exc_info=True)
            raise e
