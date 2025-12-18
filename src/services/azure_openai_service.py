import logging
from typing import Iterable, Tuple

from openai import AsyncAzureOpenAI
from openai.types.chat import ChatCompletionMessageParam

from config import Config
from utils.decorators import time_execution

logger = logging.getLogger(__name__)


class AzureOpenAIService:
    """Handle Azure OpenAI operations for chat completions"""

    def __init__(self):
        self.client = AsyncAzureOpenAI(
            azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_KEY,
            api_version=Config.AZURE_OPENAI_API_VERSION,
        )

    @time_execution
    async def chat_completion_text(
        self, messages: Iterable[ChatCompletionMessageParam], max_tokens: int = 800
    ) -> Tuple[str, int]:
        """
        Generate chat completion using GPT-4 (text only)

        Args:
            messages: List of message dictionaries
            max_tokens: Maximum tokens to generate

        Returns:
            Tuple of (response_text, tokens_used)
        """
        try:
            response = await self.client.chat.completions.create(
                model=Config.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.7,
            )

            answer = response.choices[0].message.content or ""
            tokens_used = 0

            if response.usage is not None:
                tokens_used = response.usage.total_tokens

            logger.info(f"GPT-4 text completion Tokens Used: {tokens_used}")

            return answer, tokens_used
        except Exception as e:
            logger.error(f"Failed to generate response: {str(e)}", exc_info=True)
            raise Exception(f"Failed to generate response: {str(e)}")
