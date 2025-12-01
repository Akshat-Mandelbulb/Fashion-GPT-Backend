from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchFieldDataType
)
from azure.core.credentials import AzureKeyCredential
from config import settings
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class AzureSearchService:
    """Handle Azure AI Search operations with direct data ingestion"""
    
    def __init__(self, index_name: str = None):
        credential = AzureKeyCredential(settings.AZURE_SEARCH_ADMIN_KEY)
        self.credential = credential
        self.index_client = SearchIndexClient(
            endpoint=settings.AZURE_SEARCH_ENDPOINT,
            credential=credential
        )
        
        self.current_index_name = index_name
        
        # Only create/check index if explicitly provided
        if index_name is not None:
            self._ensure_index_exists(index_name)
            self.search_client = SearchClient(
                endpoint=settings.AZURE_SEARCH_ENDPOINT,
                index_name=self.current_index_name,
                credential=credential
            )
        else:
            # Initialize without a search client (will be created when needed)
            self.search_client = None
            logger.info("AzureSearchService initialized without index (conversation-specific indexes will be created as needed)")
    
    def _ensure_index_exists(self, index_name: str):
        """Create search index if it doesn't exist or recreate if flag is set"""
        try:
            existing_indexes = [index.name for index in self.index_client.list_indexes()]
            
            if index_name in existing_indexes:
                if settings.AZURE_SEARCH_RECREATE_INDEX and index_name == settings.AZURE_SEARCH_INDEX_NAME:
                    logger.info(f"Index {index_name} exists. RECREATE flag is True. Deleting and recreating...")
                    self.index_client.delete_index(index_name)
                    self.create_index(index_name)
                else:
                    logger.info(f"Index {index_name} already exists. Using existing index.")
            else:
                logger.info(f"Index {index_name} does not exist. Creating new index...")
                self.create_index(index_name)
        except Exception as e:
            logger.error(f"Error ensuring index exists: {str(e)}")
    
    def create_index(self, index_name: str) -> None:
        """Create the fashion search index with rich metadata fields"""
        try:
            fields = [
                SimpleField(name="image_id", type=SearchFieldDataType.String, key=True),
                SimpleField(name="image_url", type=SearchFieldDataType.String),
                
                SearchableField(name="description", type=SearchFieldDataType.String, searchable=True),
                SearchableField(name="detailed_description", type=SearchFieldDataType.String, searchable=True),
                
                SearchableField(name="item_type", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="category", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="colors", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="style", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="season", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="occasion", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="material", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="brand", type=SearchFieldDataType.String, searchable=True, filterable=True, facetable=True),
                SearchableField(name="tags", type=SearchFieldDataType.String, searchable=True),
                
                SimpleField(name="designer_id", type=SearchFieldDataType.String, filterable=True),
                SimpleField(name="upload_timestamp", type=SearchFieldDataType.DateTimeOffset, filterable=True, sortable=True),
                SimpleField(name="filename", type=SearchFieldDataType.String, filterable=True),
                
                SimpleField(name="original_blob", type=SearchFieldDataType.String),
                SimpleField(name="thumbnail_small", type=SearchFieldDataType.String),
                SimpleField(name="thumbnail_medium", type=SearchFieldDataType.String),
                SimpleField(name="thumbnail_large", type=SearchFieldDataType.String)
            ]
            
            index = SearchIndex(
                name=index_name,
                fields=fields
            )
            
            self.index_client.create_index(index)
            logger.info(f"Created search index '{index_name}' with rich fashion metadata")
            
        except Exception as e:
            logger.error(f"Error creating index: {str(e)}")
            raise Exception(f"Failed to create search index: {str(e)}")
    
    def create_conversation_index(self, conversation_id: str) -> str:
        """Create a new index for a conversation"""
        index_name = f"fashion-conv-{conversation_id}"
        self.create_index(index_name)
        return index_name
    
    def set_index(self, index_name: str):
        """Switch to a different index"""
        self.current_index_name = index_name
        self.search_client = SearchClient(
            endpoint=settings.AZURE_SEARCH_ENDPOINT,
            index_name=index_name,
            credential=self.credential
        )
    
    def index_document(self, document: Dict) -> None:
        """Index a fashion item document"""
        try:
            self.search_client.upload_documents(documents=[document])
            logger.info(f"Indexed document: {document.get('image_id')}")
        except Exception as e:
            logger.error(f"Error indexing document: {str(e)}")
            raise Exception(f"Failed to index document: {str(e)}")
    
    def search(self, query_text: str, designer_id: str = None, top_k: int = 10) -> List[Dict]:
        """
        Perform keyword/text search on fashion items
        
        Args:
            query_text: Search query text
            designer_id: Filter by designer ID (optional for conversation-specific indexes)
            top_k: Number of results to return
            
        Returns:
            List of matching documents
        """
        try:
            search_filter = f"designer_id eq '{designer_id}'" if designer_id else None
            results = self.search_client.search(
                search_text=query_text if query_text else "*",
                filter=search_filter,
                top=top_k,
                include_total_count=True
            )
            
            documents = []
            for result in results:
                tags_str = result.get("tags", "")
                colors_str = result.get("colors", "")
                
                tags_list = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []
                colors_list = [c.strip() for c in colors_str.split(",") if c.strip()] if colors_str else []
                
                doc = {
                    "image_id": result.get("image_id"),
                    "image_url": result.get("image_url", ""),
                    "description": result.get("description"),
                    "detailed_description": result.get("detailed_description", ""),
                    "item_type": result.get("item_type", ""),
                    "category": result.get("category", ""),
                    "tags": tags_list,
                    "colors": colors_list,
                    "style": result.get("style", ""),
                    "season": result.get("season", ""),
                    "occasion": result.get("occasion", ""),
                    "material": result.get("material", ""),
                    "brand": result.get("brand", ""),
                    "designer_id": result.get("designer_id", ""),
                    "upload_timestamp": result.get("upload_timestamp", ""),
                    "filename": result.get("filename", ""),
                    "original_blob": result.get("original_blob"),
                    "thumbnail_small": result.get("thumbnail_small"),
                    "thumbnail_medium": result.get("thumbnail_medium"),
                    "thumbnail_large": result.get("thumbnail_large"),
                    "score": result.get("@search.score", 0)
                }
                documents.append(doc)
            
            logger.info(f"Search returned {len(documents)} results for query: {query_text}")
            return documents
            
        except Exception as e:
            logger.error(f"Error searching: {str(e)}")
            return []
    
    def delete_document(self, image_id: str) -> None:
        """Delete a document from the index"""
        try:
            self.search_client.delete_documents(documents=[{"image_id": image_id}])
            logger.info(f"Deleted document: {image_id}")
        except Exception as e:
            logger.error(f"Error deleting document: {str(e)}")