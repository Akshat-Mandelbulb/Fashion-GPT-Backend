import logging
from typing import List, Optional

from azure.core.credentials import AzureKeyCredential
from azure.search.documents.aio import SearchClient
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchableField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
)

from config import Config
from models.image_model import AiSearchImage
from utils.decorators import time_execution

logger = logging.getLogger(__name__)


class AzureSearchService:
    def __init__(self):
        self.credential: Optional[AzureKeyCredential] = None
        self.index_client: Optional[SearchIndexClient] = None
        self.search_client: Optional[SearchClient] = None

    @classmethod
    async def create(cls) -> "AzureSearchService":
        """The actual async entry point."""
        self = cls()
        # Perform async operations
        self.credential = AzureKeyCredential(Config.AZURE_SEARCH_ADMIN_KEY)
        self.index_client = SearchIndexClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT, credential=self.credential
        )

        await self._ensure_index_exists(Config.AZURE_SEARCH_INDEX_NAME)

        self.search_client = SearchClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT,
            index_name=Config.AZURE_SEARCH_INDEX_NAME,
            credential=self.credential,
        )

        return self

    async def _ensure_index_exists(self, index_name: str):
        """Create search index if it doesn't exist or recreate if flag is set"""
        if not self.index_client:
            raise ValueError("Index client not initialized")

        try:
            list_indexes = self.index_client.list_indexes()
            existing_indexes = [index.name async for index in list_indexes]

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
        if not self.index_client:
            raise ValueError("Index client not initialized")

        try:
            fields = [
                SimpleField(name="image_id", type=SearchFieldDataType.String, key=True),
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
            ]

            index = SearchIndex(name=index_name, fields=fields)

            self.index_client.create_index(index)
            logger.info(f"Index {index_name} created successfully.")
        except Exception as e:
            logger.error(f"Error creating index {index_name}: {str(e)}", exc_info=True)
            raise e

    @time_execution
    async def index_document(self, document: AiSearchImage):
        """Index a fashion item document"""
        if not self.search_client:
            raise ValueError("Search client not initialized")

        try:
            await self.search_client.upload_documents(documents=[document.asDict()])
            logger.info(f"Indexed document: {document.image_id}")
        except Exception as e:
            logger.error(f"Error indexing document: {str(e)}", exc_info=True)
            raise e

    @time_execution
    async def search(
        self,
        query_text: str,
        designer_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        top_k: int = 10,
    ) -> List[AiSearchImage]:
        """
        Perform keyword/text search on fashion items, optionally filtered by conversation or designer ID.
        """
        if not self.search_client:
            raise ValueError("Search client not initialized")

        try:
            filters = []
            if designer_id:
                filters.append(f"designer_id eq '{designer_id}'")
            if conversation_id:
                filters.append(f"conversation_id eq '{conversation_id}'")

            search_filter = " and ".join(filters) if filters else None

            logger.info(f"Searching for '{query_text}' with filter: {search_filter}")

            results = await self.search_client.search(
                search_text=query_text if query_text else "*",
                filter=search_filter,
                top=top_k,
                include_total_count=True,
            )

            images: List[AiSearchImage] = []
            async for result in results:
                images.append(AiSearchImage.from_search_result(result))

            logger.info(f"Found {len(images)} results.")
            return images
        except Exception as e:
            logger.error(f"Error searching documents: {str(e)}", exc_info=True)
            raise e

    @time_execution
    async def delete_document(self, image_id: str):
        """Delete a document from the index"""
        if not self.search_client:
            raise ValueError("Search client not initialized")

        try:
            await self.search_client.delete_documents(
                documents=[{"image_id": image_id}]
            )
            logger.info(f"Deleted document: {image_id}")
        except Exception as e:
            logger.error(f"Error deleting document {image_id}: {str(e)}", exc_info=True)
            raise e
