from typing import Dict, Iterable, List, Optional

from openai.types.chat import ChatCompletionContentPartParam, ChatCompletionMessageParam

from agents.base_agent import ProcessQueryReturnType
from models.image_model import BulkImageUploadResult
from services.azure_openai_service import AzureOpenAIService
from services.azure_search_service import AzureSearchService
from services.azure_storage_service import AzureStorageService

from .base_agent import AgentType, BaseAgent


class FashionAgent(BaseAgent):
    """
    Fashion Sub-Agent: Handles fashion queries using RAG pipeline.
    It encapsulates the search, summarization, and final generation steps.
    """

    def __init__(
        self, openai_service: AzureOpenAIService, conversation_id: Optional[str] = None
    ):
        """
        Initializes the Fashion Agent with required services and context.
        The conversation_id is used to filter documents in the shared Azure Search index.
        """
        self.openai_service = openai_service
        self.conversation_id = conversation_id

        self.search_service = AzureSearchService()
        self.storage_service = AzureStorageService()

    async def process_query(
        self,
        user_query: str,
        conversation_history: List[ChatCompletionMessageParam] = [],
        images: Optional[List[BulkImageUploadResult]] = None,
    ) -> ProcessQueryReturnType:
        """
        Handles the RAG pipeline specific to fashion queries.

        Args:
            user_query: User's fashion-related question.
            conversation_history: Previous messages (optional).

        Returns:
            Dict with 'answer', 'tokens_used', 'images', and 'agent_type'.
        """
        try:
            search_results = self.search_service.search(
                query_text=user_query, conversation_id=self.conversation_id, top_k=10
            )

            if (not search_results or len(search_results) == 0) and (
                not images or len(images) == 0
            ):
                return await self._handle_fashion_without_images(user_query)

            concise_info = ""
            if search_results:
                concise_info = self._concise_search_results(search_results, user_query)
            else:
                concise_info = (
                    "No specific items found in the catalog matching this query."
                )

            user_content_parts: List[ChatCompletionContentPartParam] = []
            prompt_text = f"""User Question: {user_query}

            Fashion Sub-Agent Report:
            {concise_info}

            Please provide a personalized fashion response.
            If specific images were found by the Sub-Agent, reference them.
            If the user uploaded an image, provide advice based on that image.
            """
            user_content_parts.append({"type": "text", "text": prompt_text})

            # 2. Image Part (User Uploaded Images)
            if images:
                for image in images:
                    if image.thumbnail_url:
                        user_content_parts.append(
                            {
                                "type": "image_url",
                                "image_url": {"url": image.thumbnail_url},
                            }
                        )

            messages: Iterable[ChatCompletionMessageParam] = [
                {
                    "role": "system",
                    "content": """You are FashNova AI, an expert fashion designer and stylist.
                    You have access to the user's uploaded images (if any) and a report of similar items found in the catalog (if any).

                    Your role as Master Agent:
                    - Provide personalized, elegant fashion advice
                    - Analyze the user's uploaded image if present
                    - Reference specific catalog images found by your Sub-Agent if relevant
                    - Be creative with outfit suggestions and styling tips
                    - Mention colors, styles, and occasions
                    - Keep responses conversational and helpful""",
                },
                {"role": "user", "content": user_content_parts},
            ]

            answer, tokens = await self.openai_service.chat_completion_text(
                messages, max_tokens=600
            )

            # Prepare results from search_results (if any)
            image_results = (
                self._prepare_image_results(search_results[:5])
                if search_results
                else []
            )

            return {
                "answer": answer,
                "tokens_used": tokens,
                "images": image_results,
                "agent_type": AgentType.FASHION,
            }

        except Exception as e:
            raise e

    def _concise_search_results(
        self, search_results: List[Dict[str, str]], user_query: str
    ) -> str:
        """
        Concise search results for the LLM prompt context.
        (Logic extracted and cleaned from original orchestrator.)
        """
        concise_items = []

        for idx, item in enumerate(search_results[:10], 1):
            tags_display = (
                ", ".join(item.get("tags", []))
                if isinstance(item.get("tags"), list)
                else item.get("tags", "N/A")
            )
            colors_display = (
                ", ".join(item.get("colors", []))
                if isinstance(item.get("colors"), list)
                else item.get("colors", "N/A")
            )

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

    async def _handle_fashion_without_images(
        self, user_query: str
    ) -> ProcessQueryReturnType:
        """
        Handle fashion queries when no images are uploaded yet.
        (Logic extracted from original orchestrator.)
        """

        messages: Iterable[ChatCompletionMessageParam] = [
            {
                "role": "system",
                "content": "You are FashNova AI, a fashion expert. The user hasn't uploaded any images yet. "
                "Provide helpful general fashion advice and encourage them to upload images for personalized recommendations.",
            },
            {"role": "user", "content": user_query},
        ]

        answer, tokens = await self.openai_service.chat_completion_text(
            messages, max_tokens=400
        )

        return {
            "answer": answer,
            "tokens_used": tokens,
            "images": [],
            "agent_type": AgentType.FASHION_NO_IMAGES,
        }

    def _prepare_image_results(
        self, items: List[Dict[str, str]]
    ) -> List[BulkImageUploadResult]:
        """
        Prepare image results with SAS URLs for frontend display.
        (Logic derived from fashion_gpt.py)
        """
        results: List[BulkImageUploadResult] = []
        for item in items:
            try:
                thumbnail_blob_name = item.get("thumbnail_large")

                if not thumbnail_blob_name:
                    continue

                thumbnail_url, _ = self.storage_service.generate_sas_url(
                    blob_name=thumbnail_blob_name,
                    container="thumbnails",
                    expiry_hours=24,
                )

                image = BulkImageUploadResult(
                    filename=item.get("filename", ""),
                    status="success",
                    message="Image uploaded and processed successfully",
                    thumbnail_url=thumbnail_url,
                )

                results.append(image)
            except Exception as e:
                raise e

        return results
