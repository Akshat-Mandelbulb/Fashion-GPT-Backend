from typing import Dict, Iterable, List, Optional

from openai.types.chat import ChatCompletionMessageParam

from agents.base_agent import ProcessQueryReturnType
from models.image_model import ImageMetadata
from services.azure_openai_service import AzureOpenAIService
from services.azure_search_service import AzureSearchService
from services.azure_storage_service import AzureStorageService

from .base_agent import AgentType, BaseAgent


class FashionAgent(BaseAgent):
    """
    Fashion Sub-Agent: Handles fashion queries using RAG pipeline.
    It encapsulates the search, summarization, and final generation steps.
    """

    def __init__(self, openai_service: AzureOpenAIService, conversation_id: Optional[str] = None):
        """
        Initializes the Fashion Agent with required services and context.
        The conversation_id is used to filter documents in the shared Azure Search index.
        """
        self.openai_service = openai_service
        self.conversation_id = conversation_id

        self.search_service = AzureSearchService()
        self.storage_service = AzureStorageService()

    async def process_query(self, user_query: str, conversation_history: List[ChatCompletionMessageParam] = []) -> ProcessQueryReturnType:
        """
        Handles the RAG pipeline specific to fashion queries.

        Args:
            user_query: User's fashion-related question.
            conversation_history: Previous messages (optional).

        Returns:
            Dict with 'answer', 'tokens_used', 'images', and 'agent_type'.
        """
        try:
            search_results = self.search_service.search(query_text=user_query, conversation_id=self.conversation_id, top_k=10)

            if not search_results or len(search_results) == 0:
                return await self._handle_fashion_without_images(user_query)

            concise_info = self._concise_search_results(search_results, user_query)

            messages: Iterable[ChatCompletionMessageParam] = [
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
                    {concise_info}

                    Please provide a personalized fashion response based on the Sub-Agent's findings. Reference specific images and their attributes.
                    """
                }
            ]

            answer, tokens = await self.openai_service.chat_completion_text(messages, max_tokens=600)

            images = self._prepare_image_results(search_results[:5])

            return {
                "answer": answer,
                "tokens_used": tokens,
                "images": images,
                "agent_type": AgentType.FASHION
            }

        except Exception as e:
            raise e

    def _concise_search_results(self, search_results: List[Dict[str, str]], user_query: str) -> str:
        """
        Concise search results for the LLM prompt context.
        (Logic extracted and cleaned from original orchestrator.)
        """
        concise_items = []

        for idx, item in enumerate(search_results[:10], 1):
            tags_display = ', '.join(item.get('tags', [])) if isinstance(item.get('tags'), list) else item.get('tags', 'N/A')
            colors_display = ', '.join(item.get('colors', [])) if isinstance(item.get('colors'), list) else item.get('colors', 'N/A')

            item_info = f"""
            Image {idx}:
            - Description: {item.get('description', 'N/A')}
            - Type: {item.get('item_type', 'N/A')}
            - Colors: {colors_display}
            - Style: {item.get('style', 'N/A')}
            - Occasion: {item.get('occasion', 'N/A')}
            - Material: {item.get('material', 'N/A')}
            - Tags: {tags_display}
            """
            concise_items.append(item_info.strip())

        # Use chr(10) to safely join with newlines inside the f-string context
        concise = f"""Total relevant images found: {len(search_results)}
        {chr(10).join(concise_items)}
        Note: All images have Azure Blob Storage URLs available for display."""

        return concise

    async def _handle_fashion_without_images(self,user_query: str) -> ProcessQueryReturnType:
        """
        Handle fashion queries when no images are uploaded yet.
        (Logic extracted from original orchestrator.)
        """

        messages: Iterable[ChatCompletionMessageParam] = [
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

        answer, tokens = await self.openai_service.chat_completion_text(messages, max_tokens=400)

        return {
            "answer": answer,
            "tokens_used": tokens,
            "images": [],
            "agent_type": AgentType.FASHION_NO_IMAGES
        }

    def _prepare_image_results(self, items: List[Dict[str, str]]) -> List[ImageMetadata]:
        """
        Prepare image results with SAS URLs for frontend display.
        (Logic derived from fashion_gpt.py)
        """
        results: List[ImageMetadata] = []
        for item in items:
            try:
                thumbnail_blob_name = item.get('thumbnail_large')

                if not thumbnail_blob_name:
                    continue

                thumbnail_url = self.storage_service.generate_sas_url(blob_name=thumbnail_blob_name, container="thumbnails", expiry_hours=24)

                image = ImageMetadata.from_result_dict(item)

                image.url = thumbnail_url

                results.append(image)
            except Exception as e:
                raise e

        return results
