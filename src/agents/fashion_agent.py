import logging
from typing import Iterable, List, Optional

from openai.types.chat import ChatCompletionContentPartParam, ChatCompletionMessageParam

from agents.base_agent import ProcessQueryReturnType
from models.image_model import (
    AiSearchImage,
    BulkImageUploadResult,
    BulkUploadStatus,
    ImageMetadata,
)
from services.azure_openai_service import AzureOpenAIService
from services.azure_search_service import AzureSearchService
from services.azure_storage_service import AzureStorageService
from services.images_service import ImagesService
from utils.decorators import time_execution

from .base_agent import AgentType, BaseAgent

logger = logging.getLogger(__name__)


class FashionAgent(BaseAgent):
    """
    Fashion Sub-Agent: Handles fashion queries using RAG pipeline.
    It encapsulates the search, summarization, and final generation steps.
    """

    openai_service: Optional[AzureOpenAIService] = None
    conversation_id: Optional[str] = None

    search_service: Optional[AzureSearchService] = None
    storage_service: Optional[AzureStorageService] = None

    @classmethod
    async def create(
        cls, openai_service: AzureOpenAIService, conversation_id: Optional[str] = None
    ) -> "FashionAgent":
        self = cls()
        self.openai_service = openai_service
        self.conversation_id = conversation_id
        self.search_service = await AzureSearchService.create()
        self.storage_service = await AzureStorageService.create()

        return self

    @time_execution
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
        if not self.search_service:
            raise ValueError("Search service not initialized")
        if not self.storage_service:
            raise ValueError("Storage service not initialized")
        if not self.openai_service:
            raise ValueError("OpenAI service not initialized")

        try:
            search_results = await self.search_service.search(
                query_text=user_query, conversation_id=self.conversation_id, top_k=10
            )

            if (not search_results or len(search_results) == 0) and (
                not images or len(images) == 0
            ):
                return await self._handle_fashion_without_images(
                    user_query, conversation_history
                )

            concise_info = ""
            if search_results:
                concise_info = self._concise_search_results(search_results)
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
                    if image and image.image and image.image.original_url:
                        user_content_parts.append(
                            {
                                "type": "image_url",
                                "image_url": {"url": image.image.original_url},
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
                *conversation_history,
                {"role": "user", "content": user_content_parts},
            ]

            answer, tokens = await self.openai_service.chat_completion_text(
                messages, max_tokens=600
            )

            image_ids = (
                [item.image_id for item in search_results] if search_results else []
            )
            image_results = await ImagesService.get_images_by_ids(image_ids)

            return ProcessQueryReturnType(
                answer=answer,
                tokens_used=tokens,
                images=image_results,
                agent_type=AgentType.FASHION,
            )
        except Exception as e:
            raise e

    def _concise_search_results(self, search_results: List[AiSearchImage]) -> str:
        """
        Concise search results for the LLM prompt context.
        (Logic extracted and cleaned from original orchestrator.)
        """
        concise_items = []

        for idx, item in enumerate(search_results[:10], 1):
            item_info = f"""
            Image {idx}:
            - Description: {item.description}
            - {item.detailed_description}
            - Type: {",".join(item.item_type)}
            - Colors: {",".join([c.get("name", "") for c in item.primary_color])},{",".join([c.get("name", "") for c in item.colors])}
            - Style: {",".join(item.style)}
            - Occasion: {",".join(item.occasion)}
            - Material: {",".join(item.material)}
            - Tags: {",".join(item.tags)}
            - Pattern: {",".join(item.pattern)}
            - Brand: {",".join(item.brand)}
            - Category: {",".join(item.category)}
            - Fabric: {",".join(item.fabric)}
            - Shade: {",".join(item.shade)}
            - Season: {",".join(item.season)}
            """
            concise_items.append(item_info.strip())

        # Use chr(10) to safely join with newlines inside the f-string context
        concise = f"""Total relevant images found: {len(search_results)}
        {chr(10).join(concise_items)}
        Note: All images have Azure Blob Storage URLs available for display."""

        return concise

    @time_execution
    async def _handle_fashion_without_images(
        self,
        user_query: str,
        conversation_history: List[ChatCompletionMessageParam] = [],
    ) -> ProcessQueryReturnType:
        """
        Handle fashion queries when no images are uploaded yet.
        (Logic extracted from original orchestrator.)
        """
        if not self.openai_service:
            raise ValueError("OpenAI service not initialized")

        messages: Iterable[ChatCompletionMessageParam] = [
            {
                "role": "system",
                "content": "You are FashNova AI, a fashion expert. The user hasn't uploaded any images yet. "
                "Provide helpful general fashion advice and encourage them to upload images for personalized recommendations.",
            },
            *conversation_history,
            {"role": "user", "content": user_query},
        ]

        answer, tokens = await self.openai_service.chat_completion_text(
            messages, max_tokens=400
        )

        return ProcessQueryReturnType(
            answer=answer,
            tokens_used=tokens,
            images=[],
            agent_type=AgentType.FASHION,
        )

    @time_execution
    async def _prepare_image_results(
        self, items: List[ImageMetadata]
    ) -> List[BulkImageUploadResult]:
        """
        Prepare image results with SAS URLs for frontend display.
        (Logic derived from fashion_gpt.py)
        """
        results: List[BulkImageUploadResult] = []
        for item in items:
            try:
                image = await ImagesService.get_image_by_id(item.image_id)

                result = BulkImageUploadResult(
                    filename=image.filename,
                    image=image,
                    message="Image searched successfully",
                    status=BulkUploadStatus.SUCCESS,
                )

                results.append(result)
            except Exception as e:
                raise e

        return results
