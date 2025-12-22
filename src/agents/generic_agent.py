from logging import getLogger
from typing import List, Optional

from openai.types.chat import ChatCompletionMessageParam

from models.image_model import BulkImageUploadResult
from services.azure_openai_service import AzureOpenAIService
from utils.decorators import time_execution

from .base_agent import AgentType, BaseAgent, ProcessQueryReturnType

logger = getLogger(__name__)


class GenericAgent(BaseAgent):
    def __init__(self, openai_service: AzureOpenAIService) -> None:
        self.openai_service = openai_service

    @time_execution
    async def process_query(
        self,
        user_query: str,
        conversation_history: List[ChatCompletionMessageParam] = [],
        images: Optional[List[BulkImageUploadResult]] = None,
    ) -> ProcessQueryReturnType:
        """
        Handles generic queries by calling the LLM directly with a system prompt.
        """

        try:
            system_instruction = (
                "You are FashNova AI, a specialized assistant strictly limited to the domain of Fashion and Style. "
                "You are NOT a general purpose AI assistant."
                "\n\n"
                "### INSTRUCTIONS ###"
                "\n1. **Greetings & Chitchat:** You may respond warmly to standard greetings (e.g., 'Hi', 'How are you?', 'Good morning')."
                "\n2. **Identity Questions:** If asked who you are, define yourself as a Fashion AI Assistant."
                "\n3. **The Restriction:** You must REFUSE to answer ANY question that falls outside the scope of Fashion, Clothing, Style, or Aesthetics."
                "\n   - Do not answer questions about Technology, Coding, Math, Science, History, Politics, Sports, General Facts, or World News."
                "\n   - Do not summarize documents or explain concepts unrelated to fashion."
                "\n4. **Refusal Style:** Be polite but firm. State clearly that your expertise is limited to fashion."
                "\n\n"
                "### BEHAVIOR EXAMPLES ###"
                "\n- User: 'Hello' -> You: 'Hello! I am FashNova AI. How can I help you with your style today?'"
                "\n- User: [ANY non-fashion question] -> You: 'I apologize, but I am designed exclusively for fashion advice. I cannot assist with other topics.'"
            )

            messages: List[ChatCompletionMessageParam] = [
                {"role": "system", "content": system_instruction}
            ]
            if conversation_history:
                # Use only the last 5 messages for brief history context
                messages.extend(conversation_history[-5:])

            messages.append({"role": "user", "content": user_query})

            answer, tokens = await self.openai_service.chat_completion_text(
                messages, max_tokens=200
            )

            return ProcessQueryReturnType(
                answer=answer,
                tokens_used=tokens,
                images=[],
                agent_type=AgentType.GENERIC,
            )
        except Exception as e:
            logger.error(f"Error processing query: {e}")
            raise e
