from logging import getLogger
from typing import Coroutine, Dict, Iterable, List

from openai.types.chat import ChatCompletionMessageParam

from services.azure_openai_service import AzureOpenAIService

from .base_agent import AgentType, BaseAgent, ProcessQueryReturnType

logger = getLogger(__name__)


class GenericAgent(BaseAgent):
    def __init__(self, openai_service: AzureOpenAIService) -> None:
        self.openai_service = openai_service

    async def process_query(self, user_query: str, conversation_history: List[ChatCompletionMessageParam]=[]) -> ProcessQueryReturnType:
        """
        Handles generic queries by calling the LLM directly with a system prompt.
        """

        try:
            messages: List[ChatCompletionMessageParam] = [
                {
                    "role": "system",
                    "content": "You are FashNova AI, a friendly and elegant fashion assistant. "
                               "You are currently responding to a general greeting or conversation. "
                               "Be warm, professional, and brief. Mention that you can help with fashion advice and image analysis."
                }
            ]
            if conversation_history:
                # Use only the last 5 messages for brief history context
                messages.extend(conversation_history[-5:])

            messages.append({"role":"user", "content": user_query})

            answer, tokens = await self.openai_service.chat_completion_text(messages, max_tokens=200)

            return {
                "answer": answer,
                "agent_type": AgentType.GENERIC,
                "images": [],
                "tokens_used": tokens
            }
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            raise e
