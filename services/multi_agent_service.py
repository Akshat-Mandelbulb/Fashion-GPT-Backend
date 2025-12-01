from services.azure_openai import AzureOpenAIService
from services.azure_search import AzureSearchService
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)


class MultiAgentOrchestrator:
    """
    Multi-agent orchestration system for FashNova AI
    
    Architecture:
    - Master Agent: Handles all queries and orchestrates sub-agents
    - Fashion Sub-Agent: Searches Azure AI Search index for fashion-related queries
    """
    
    def __init__(self, conversation_index_name: str = None):
        self.openai_service = AzureOpenAIService()
        self.conversation_index_name = conversation_index_name
        logger.info(f"Initialized MultiAgentOrchestrator with index: {conversation_index_name}")
    
    def classify_query(self, user_query: str) -> str:
        """
        Master Agent: Classify if query is generic or fashion-related
        
        Returns:
            "generic" or "fashion"
        """
        try:
            classification_prompt = f"""You are a query classifier for a fashion AI assistant.
Classify the following user query as either "generic" or "fashion".

Generic queries: greetings (hi, hello), general conversation, thank you, etc.
Fashion queries: questions about clothes, colors, styles, outfits, images, fashion advice, etc.

User query: "{user_query}"

Respond with ONLY one word: "generic" or "fashion"
"""
            
            messages = [
                {"role": "system", "content": "You are a query classifier. Respond with only 'generic' or 'fashion'."},
                {"role": "user", "content": classification_prompt}
            ]
            
            response, _ = self.openai_service.chat_completion_text(messages, max_tokens=10)
            classification = response.strip().lower()
            
            if "fashion" in classification:
                return "fashion"
            else:
                return "generic"
                
        except Exception as e:
            logger.error(f"Error classifying query: {str(e)}")
            return "fashion"
    
    def handle_generic_query(self, user_query: str, conversation_history: List[Dict] = None) -> Dict:
        """
        Master Agent: Handle generic queries directly without sub-agent
        
        Args:
            user_query: User's question
            conversation_history: Previous messages (optional)
            
        Returns:
            Dict with 'answer', 'tokens_used', 'images'
        """
        try:
            messages = [
                {
                    "role": "system",
                    "content": "You are FashNova AI, a friendly and elegant fashion assistant. "
                               "You are currently responding to a general greeting or conversation. "
                               "Be warm, professional, and brief. Mention that you can help with fashion advice and image analysis."
                }
            ]
            
            if conversation_history:
                messages.extend(conversation_history[-5:])
            
            messages.append({"role": "user", "content": user_query})
            
            answer, tokens = self.openai_service.chat_completion_text(messages, max_tokens=200)
            
            logger.info(f"Master Agent handled generic query: '{user_query}'")
            
            return {
                "answer": answer,
                "tokens_used": tokens,
                "images": [],
                "agent_type": "master"
            }
            
        except Exception as e:
            logger.error(f"Error handling generic query: {str(e)}")
            raise
    
    def handle_fashion_query(self, user_query: str, conversation_history: List[Dict] = None) -> Dict:
        """
        Master Agent delegates to Fashion Sub-Agent
        
        Fashion Sub-Agent:
        1. Searches conversation's Azure AI Search index
        2. Fetches relevant images and metadata
        3. Concises information
        4. Returns to Master Agent
        
        Master Agent:
        1. Receives concised information from Sub-Agent
        2. Generates final answer for user
        3. Includes image URLs
        
        Args:
            user_query: User's fashion-related question
            conversation_history: Previous messages (optional)
            
        Returns:
            Dict with 'answer', 'tokens_used', 'images'
        """
        try:
            if not self.conversation_index_name:
                return self._handle_fashion_without_images(user_query)
            
            logger.info(f"Fashion Sub-Agent: Searching index '{self.conversation_index_name}'")
            search_service = AzureSearchService(index_name=self.conversation_index_name)
            search_results = search_service.search(user_query, top_k=10)
            
            if not search_results or len(search_results) == 0:
                return self._handle_fashion_without_images(user_query)
            
            concised_info = self._concise_search_results(search_results, user_query)
            
            logger.info(f"Fashion Sub-Agent: Found {len(search_results)} relevant images")
            
            messages = [
                {
                    "role": "system",
                    "content": """You are FashNova AI, an expert fashion designer and stylist.
                    
Your Fashion Sub-Agent has searched the user's uploaded fashion images and found relevant items.
You will receive concised information about the images.

Your role as Master Agent:
- Provide personalized, elegant fashion advice
- Reference specific images found by your Sub-Agent
- Be creative with outfit suggestions and styling tips
- Mention colors, styles, and occasions
- Keep responses conversational and helpful"""
                },
                {
                    "role": "user",
                    "content": f"""User Question: {user_query}

Fashion Sub-Agent Report:
{concised_info}

Please provide a personalized fashion response based on the Sub-Agent's findings. Reference specific images and their attributes."""
                }
            ]
            
            answer, tokens = self.openai_service.chat_completion_text(messages, max_tokens=600)
            
            images = []
            for item in search_results[:5]:
                # Handle tags - could be string or list
                tags = item.get('tags', '')
                if isinstance(tags, str):
                    tags = tags.split(', ') if tags else []
                elif not isinstance(tags, list):
                    tags = []
                
                # Handle colors - could be string or list
                colors = item.get('colors', '')
                if isinstance(colors, str):
                    colors = colors.split(', ') if colors else []
                elif not isinstance(colors, list):
                    colors = []
                
                images.append({
                    "url": item.get('image_url', ''),
                    "description": item.get('description', ''),
                    "tags": tags,
                    "colors": colors
                })
            
            logger.info(f"Master Agent generated fashion response with {len(images)} images")
            
            return {
                "answer": answer,
                "tokens_used": tokens,
                "images": images,
                "agent_type": "master_with_subagent"
            }
            
        except Exception as e:
            logger.error(f"Error in fashion query handling: {str(e)}")
            raise
    
    def _concise_search_results(self, search_results: List[Dict], user_query: str) -> str:
        """
        Fashion Sub-Agent: Concise search results for Master Agent
        
        Args:
            search_results: Raw search results from Azure AI Search
            user_query: Original user query for context
            
        Returns:
            Concised information string
        """
        concised_items = []
        
        for idx, item in enumerate(search_results[:10], 1):
            item_info = f"""
Image {idx}:
- Description: {item.get('description', 'N/A')}
- Type: {item.get('item_type', 'N/A')}
- Colors: {item.get('colors', 'N/A')}
- Style: {item.get('style', 'N/A')}
- Occasion: {item.get('occasion', 'N/A')}
- Material: {item.get('material', 'N/A')}
- Tags: {item.get('tags', 'N/A')}
"""
            concised_items.append(item_info.strip())
        
        concised = f"""Total relevant images found: {len(search_results)}

{chr(10).join(concised_items)}

Note: All images have Azure Blob Storage URLs available for display.
"""
        
        return concised
    
    def _handle_fashion_without_images(self, user_query: str) -> Dict:
        """
        Handle fashion queries when no images are uploaded yet
        """
        logger.info("No images found in conversation - providing general fashion advice")
        
        messages = [
            {
                "role": "system",
                "content": "You are FashNova AI, a fashion expert. The user hasn't uploaded any images yet. "
                           "Provide helpful general fashion advice and encourage them to upload images for personalized recommendations."
            },
            {
                "role": "user",
                "content": user_query
            }
        ]
        
        answer, tokens = self.openai_service.chat_completion_text(messages, max_tokens=400)
        
        return {
            "answer": answer,
            "tokens_used": tokens,
            "images": [],
            "agent_type": "master_no_images"
        }
    
    def process_query(self, user_query: str, conversation_history: List[Dict] = None) -> Dict:
        """
        Main orchestration method
        
        Master Agent Flow:
        1. Classify query type (generic vs fashion)
        2. Route to appropriate handler
        3. Return final response
        
        Args:
            user_query: User's question
            conversation_history: Previous messages (optional)
            
        Returns:
            Dict with answer, images, and metadata
        """
        logger.info(f"Master Agent: Processing query: '{user_query[:50]}...'")
        
        query_type = self.classify_query(user_query)
        
        logger.info(f"Master Agent: Query classified as '{query_type}'")
        
        if query_type == "generic":
            return self.handle_generic_query(user_query, conversation_history)
        else:
            return self.handle_fashion_query(user_query, conversation_history)