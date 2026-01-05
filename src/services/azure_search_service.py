import logging
from typing import Any, Dict, List, Optional

from azure.core.credentials import AzureKeyCredential
from azure.search.documents.aio import SearchClient
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
)

from config import Config
from models.image_model import AiSearchImage
from models.moodboard_model import (
    ColorPalette,
    MoodboardReferenceType,
    MoodboardRequest,
    Styles,
)
from utils.decorators import time_execution

logger = logging.getLogger(__name__)


class AzureSearchService:
    _instance: Optional["AzureSearchService"] = None
    credential: Optional[AzureKeyCredential] = None
    index_client: Optional[SearchIndexClient] = None
    search_client: Optional[SearchClient] = None

    @classmethod
    async def create(
        cls, ensure_indexes: Optional[bool] = False
    ) -> "AzureSearchService":
        """The actual async entry point."""
        logger.info("Starting AzureSearchService initialization...")
        if cls._instance:
            logger.info("AzureSearchService instance already exists.")
            return cls._instance

        cls._instance = cls()
        cls._instance.credential = AzureKeyCredential(Config.AZURE_SEARCH_ADMIN_KEY)
        cls._instance.index_client = SearchIndexClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT, credential=cls._instance.credential
        )

        if ensure_indexes:
            await cls._instance._ensure_index_exists(Config.AZURE_SEARCH_INDEX_NAME)
        else:
            logger.info("Skipping index existence check (ensure_indexes=False)")

        cls._instance.search_client = SearchClient(
            endpoint=Config.AZURE_SEARCH_ENDPOINT,
            index_name=Config.AZURE_SEARCH_INDEX_NAME,
            credential=cls._instance.credential,
        )

        return cls._instance

    async def _ensure_index_exists(self, index_name: str):
        """Create search index if it doesn't exist or recreate if flag is set"""
        if not self.index_client:
            raise ValueError("Index client not initialized")

        try:
            logger.info(f"Checking for existing indexes in Azure Search...")
            list_indexes = self.index_client.list_indexes()
            existing_indexes = [index.name async for index in list_indexes]
            logger.info(f"Found existing indexes: {existing_indexes}")

            if Config.AZURE_SEARCH_RECREATE_INDEX and index_name in existing_indexes:
                logger.info(f"Recreating index: {index_name}")
                await self.index_client.delete_index(index_name)
                # Remove from existing_indexes so it triggers creation below
                existing_indexes.remove(index_name)

            if index_name not in existing_indexes:
                logger.info(f"Creating index: {index_name}")
                await self.create_index(index_name)
        except Exception as e:
            logger.error(f"Error ensuring index exists: {str(e)}", exc_info=True)
            raise e

    async def create_index(self, index_name: str):
        """Create the fashion search index with rich metadata fields"""
        if not self.index_client:
            raise ValueError("Index client not initialized")

        try:
            fields = [
                SimpleField(name="image_id", type=SearchFieldDataType.String, key=True),
                SearchField(
                    name="description", type=SearchFieldDataType.String, searchable=True
                ),
                SearchField(
                    name="detailed_description",
                    type=SearchFieldDataType.String,
                    searchable=True,
                ),
                SearchField(
                    name="item_type",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="category",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="colors",
                    type=SearchFieldDataType.Collection(
                        SearchFieldDataType.ComplexType
                    ),
                    fields=[
                        SearchableField(
                            name="name",
                            type=SearchFieldDataType.String,
                            searchable=True,
                            filterable=True,
                            facetable=True,
                        ),
                        SimpleField(
                            name="hex", type=SearchFieldDataType.String, filterable=True
                        ),
                    ],
                ),
                SearchField(
                    name="style",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="season",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="occasion",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="material",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="brand",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                    facetable=True,
                ),
                SearchField(
                    name="tags",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                ),
                SearchField(
                    name="primary_color",
                    type=SearchFieldDataType.Collection(
                        SearchFieldDataType.ComplexType
                    ),
                    fields=[
                        SearchableField(
                            name="name",
                            type=SearchFieldDataType.String,
                            searchable=True,
                            filterable=True,
                            facetable=True,
                        ),
                        SimpleField(
                            name="hex", type=SearchFieldDataType.String, filterable=True
                        ),
                    ],
                ),
                SearchField(
                    name="shade",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                ),
                SearchField(
                    name="fabric",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                ),
                SearchField(
                    name="pattern",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    searchable=True,
                    filterable=True,
                ),
                # NEW FIELD: Used to filter documents specific to a conversation
                SimpleField(
                    name="conversation_id",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    filterable=True,
                ),
                SimpleField(
                    name="collection_id",
                    type=SearchFieldDataType.Collection(SearchFieldDataType.String),
                    filterable=True,
                ),
            ]

            index = SearchIndex(name=index_name, fields=fields)

            logger.info(f"Sending create index request for {index_name}...")
            await self.index_client.create_index(index)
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
        query_text: Optional[str] = "*",
        designer_id: Optional[str] = None,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
        top_k: int = 10,
        search_mode="all",
    ) -> List[AiSearchImage]:
        """
        Perform keyword/text search on fashion items, optionally filtered by conversation or designer ID.
        """
        if not self.search_client:
            raise ValueError("Search client not initialized")

        try:
            filters = []
            if designer_id:
                filters.append(f"designer_id/any(c: c eq '{designer_id}')")
            if conversation_id:
                filters.append(f"conversation_id/any(c: c eq '{conversation_id}')")
            if collection_id:
                filters.append(f"collection_id/any(c: c eq '{collection_id}')")

            search_filter = " and ".join(filters) if filters else None

            logger.info(f"Searching for '{query_text}' with filter: {search_filter}")

            results = await self.search_client.search(
                search_text=query_text,
                filter=search_filter,
                top=top_k,
                include_total_count=True,
                search_mode=search_mode,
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

    async def get_color_palette(self, request: MoodboardRequest) -> ColorPalette:
        top_k = 100

        if request.referenceType == MoodboardReferenceType.CONVERSATION:
            results = await self.search(
                conversation_id=request.referenceId, top_k=top_k
            )
        else:
            results = await self.search(collection_id=request.referenceId, top_k=top_k)

        # Extract names from color objects {name: str, hex: str}
        all_colors: List[Dict[str, str]] = []
        for doc in results:
            for c in doc.colors + doc.primary_color:
                all_colors.append(c)

        all_primary_color: List[Dict[str, str]] = []
        for doc in results:
            for p in doc.primary_color:
                all_primary_color.append(p)

        all_shades = [s for doc in results for s in doc.shade if s]

        def get_top(items, n):
            if not items:
                return []

            counts: Dict[str, Any] = {}
            for item in items:
                # Use tuple of items as key for dicts to make them hashable
                key = item.get("name", "") if isinstance(item, dict) else item

                if key in counts:
                    counts[key]["count"] += 1
                else:
                    counts[key] = {"item": item, "count": 1}

            sorted_items = sorted(
                counts.values(), key=lambda x: x["count"], reverse=True
            )
            return [(x["item"], x["count"]) for x in sorted_items[:n]]

        top_colors = get_top(all_colors, 10)

        # Create a dictionary for distribution using names (strings) as keys
        # This aligns with the ListField(StringField) expectation (it likely iterates keys)
        color_dist = {}
        for item, count in top_colors:
            if isinstance(item, dict):
                name = item.get("name")
                if name:
                    color_dist[name] = count
            else:
                color_dist[item] = count

        palette = ColorPalette(
            dominant_colors=[c[0] for c in top_colors if c[0]],
            primary_colors=[p[0] for p in get_top(all_primary_color, 5) if p[0]],
            shades=[s[0] for s in get_top(all_shades, 5) if s[0]],
            color_distribution=color_dist,
        )

        return palette

    async def get_style_summary(self, request: MoodboardRequest) -> Styles:
        top_k = 100

        if request.referenceType == MoodboardReferenceType.CONVERSATION:
            results = await self.search(
                conversation_id=request.referenceId, top_k=top_k
            )
        else:
            results = await self.search(collection_id=request.referenceId, top_k=top_k)

        def top5(items):
            counts = {x: items.count(x) for x in set(items)}
            return [
                k
                for k, v in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:5]
                if k
            ]

        # Flatten all attributes across results
        all_styles = [s for d in results for s in d.style]
        all_fabrics = [f for d in results for f in (d.fabric + d.material) if f]
        all_patterns = [p for d in results for p in d.pattern if p]
        all_occasions = [o for d in results for o in d.occasion if o]

        styles = Styles(
            dominant_styles=top5(all_styles),
            fabrics=top5(all_fabrics),
            patterns=top5(all_patterns),
            occasions=top5(all_occasions),
            total_items=len(results),
        )

        return styles

    async def close(self):
        """Close all Azure Search clients to prevent resource leaks"""
        try:
            if self.search_client:
                await self.search_client.close()
                logger.info("Search client closed")
            if self.index_client:
                await self.index_client.close()
                logger.info("Index client closed")
        except Exception as e:
            logger.error(f"Error closing Azure Search clients: {str(e)}", exc_info=True)

    async def __aenter__(self):
        """Context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup resources"""
        await self.close()
