import logging
from typing import List, Optional

from openai.types.chat import ChatCompletionContentPartParam, ChatCompletionMessageParam

from models.image_model import BulkImageUploadResult
from services.azure_openai_service import AzureOpenAIService

logger = logging.getLogger(__name__)


class SummarizerAgent:
    def __init__(
        self,
    ) -> None:
        pass

    async def process_query(
        self,
        user_query: str,
        ai_response: str,
        images: Optional[List[BulkImageUploadResult]] = None,
    ) -> str:
        """
        Generates a concise title (6-8 words) for the conversation based on the first interaction.
        """
        try:
            openai_service = AzureOpenAIService()

            system_instruction = (
                "You are a helpful assistant tasked with titling conversations. "
                "Analyze the following User Query and AI Response. "
                "Generate a short, descriptive title for this conversation. "
                "The title must be between 6 to 8 words maximum. "
                "Do not use quotation marks. Do not use 'Title:' prefix."
            )

            content: List[ChatCompletionContentPartParam] = [
                {
                    "type": "text",
                    "text": f"User Query: {user_query}\nAI Response: {ai_response}",
                }
            ]

            if images:
                for image in images:
                    if image and image.image and image.image.original_url:
                        content.append(
                            {
                                "type": "image_url",
                                "image_url": {"url": image.image.original_url},
                            }
                        )

            messages: List[ChatCompletionMessageParam] = [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": content},
            ]

            title, _ = await openai_service.chat_completion_text(
                messages, max_tokens=20
            )

            logger.info(f"Generated title: {title}")

            return title.strip().strip('"')

        except Exception as e:
            logger.error(f"Error generating title: {e}")
            return "New Conversation"  # Fallback title
