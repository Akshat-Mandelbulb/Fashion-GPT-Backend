from services.azure_openai import AzureOpenAIService
from services.azure_search import AzureSearchService
from services.azure_storage import AzureStorageService
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)


class FashionGPTService:
    """Main service for fashion GPT queries using Azure AI Vision analysis"""
    
    def __init__(self):
        self.openai_service = AzureOpenAIService()
        self.search_service = AzureSearchService()
        self.storage_service = AzureStorageService()
    
    def query(self, question: str, designer_id: str) -> Dict:
        """
        Process fashion query using GPT-4 with rich metadata from Azure AI Vision
        
        Args:
            question: User's fashion query
            designer_id: Designer identifier
            
        Returns:
            Dictionary with answer, images, and metadata
        """
        try:
            search_results = self.search_service.search(
                query_text=question,
                designer_id=designer_id,
                top_k=10
            )
            
            if not search_results:
                return {
                    "answer": "I don't have any fashion items in your collection yet. Please upload some images to get started!",
                    "images": [],
                    "tokens_used": 0,
                    "query_type": "empty"
                }
            
            answer, tokens = self._analyze_with_metadata(question, search_results[:10])
            images = self._prepare_image_results(search_results[:6])
            
            return {
                "answer": answer,
                "images": images,
                "tokens_used": tokens,
                "query_type": "text"
            }
            
        except Exception as e:
            logger.error(f"Error processing query: {str(e)}")
            return {
                "answer": f"I encountered an error processing your request. Please try again or rephrase your question.",
                "images": [],
                "tokens_used": 0,
                "query_type": "error"
            }
    
    def _analyze_with_metadata(self, question: str, items: List[Dict]) -> tuple[str, int]:
        """Use GPT-4 with rich metadata from Azure AI Vision analysis"""
        
        items_context = []
        for idx, item in enumerate(items, 1):
            context = f"{idx}. {item['description']}"
            
            if item.get('item_type'):
                context += f" | Type: {item['item_type']}"
            if item.get('category'):
                context += f" | Category: {item['category']}"
            if item.get('style'):
                context += f" | Style: {item['style']}"
            if item.get('tags'):
                context += f" | Tags: {', '.join(item['tags'][:5])}"
            if item.get('colors'):
                context += f" | Colors: {', '.join(item['colors'])}"
            if item.get('season'):
                context += f" | Season: {item['season']}"
            if item.get('occasion'):
                context += f" | Occasion: {item['occasion']}"
            if item.get('material'):
                context += f" | Material: {item['material']}"
            
            items_context.append(context)
        
        context_text = "\n".join(items_context)
        
        messages = [
            {
                "role": "system",
                "content": "You are FashNova AI, a professional fashion designer and stylist. Provide concise, expert fashion advice in a single paragraph format. Keep your response to 10 lines maximum. Be direct and insightful."
            },
            {
                "role": "user",
                "content": f"Based on these fashion items from my collection (analyzed by Azure AI Vision):\n\n{context_text}\n\nQuestion: {question}\n\nProvide a brief, paragraph-format response with styling advice. Maximum 10 lines."
            }
        ]
        
        return self.openai_service.chat_completion_text(messages, max_tokens=300)
    
    def _prepare_image_results(self, items: List[Dict]) -> List[Dict]:
        """Prepare image results with SAS URLs for frontend"""
        
        results = []
        for item in items:
            try:
                thumbnail_url = self.storage_service.generate_sas_url(
                    blob_name=item['thumbnail_large'],
                    container='thumbnails',
                    expiry_hours=24
                )
                
                results.append({
                    "image_id": item['image_id'],
                    "url": thumbnail_url,
                    "description": item.get('detailed_description', item['description']),
                    "tags": item.get('tags', []),
                    "colors": item.get('colors', [])
                })
            except Exception as e:
                logger.error(f"Error preparing image result: {str(e)}")
        
        return results