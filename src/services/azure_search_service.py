import logging
from typing import Dict, List, Optional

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
                    name="aspect_ratio",
                    type=SearchFieldDataType.Double,
                    filterable=True,
                ),
                SimpleField(
                    name="expiry", type=SearchFieldDataType.Int64, filterable=True
                ),
                SimpleField(
                    name="height", type=SearchFieldDataType.Double, filterable=True
                ),
                SimpleField(
                    name="width", type=SearchFieldDataType.Double, filterable=True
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
        top_k: int = 10,
    ) -> List[Dict[str, str]]:
        """
        Perform keyword/text search on fashion items, optionally filtered by conversation or designer ID.
        """
        try:
            filters = []
            if designer_id:
                filters.append(f"designer_id eq '{designer_id}'")
            if conversation_id:
                filters.append(f"conversation_id eq '{conversation_id}'")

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
                    "conversation_id": result.get(
                        "conversation_id", ""
                    ),  # Add new field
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

    @time_execution
    def delete_document(self, image_id: str):
        """Delete a document from the index"""
        try:
            self.search_client.delete_documents(documents=[{"image_id": image_id}])
            logger.info(f"Deleted document: {image_id}")
        except Exception as e:
            logger.error(f"Error deleting document {image_id}: {str(e)}", exc_info=True)
            raise e
