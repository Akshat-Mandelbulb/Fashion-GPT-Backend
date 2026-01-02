import logging
from typing import Dict, Iterable, List, Optional

from openai.types.chat import ChatCompletionContentPartParam, ChatCompletionMessageParam

from agents.base_agent import AgentType, BaseAgent, ProcessQueryReturnType
from agents.fashion_agent import FashionAgent
from agents.generic_agent import GenericAgent
from models.image_model import BulkImageUploadResult
from services.azure_openai_service import AzureOpenAIService
from utils.decorators import time_execution

logger = logging.getLogger(__name__)


class MasterOrchestrator(BaseAgent):
    """
    Master Agent: Handles all queries, classifies them, and routes them
    to the appropriate specialized sub-agent (GenericAgent or FashionAgent).
    """

    def __init__(self, conversation_id: Optional[str]):
        self.openai_service = AzureOpenAIService()
        self.conversation_id = conversation_id

        self.agents: Optional[Dict[AgentType, BaseAgent | None]] = None

    @classmethod
    async def create(cls, conversation_id: Optional[str]) -> "MasterOrchestrator":
        self = cls(conversation_id)

        self.agents = {
            AgentType.GENERIC: GenericAgent(openai_service=self.openai_service),
            AgentType.FASHION: await FashionAgent.create(
                openai_service=self.openai_service, conversation_id=conversation_id
            ),
        }

        return self

    @time_execution
    async def classify_query_agent(
        self, user_query: str, images: Optional[List[BulkImageUploadResult]] = None
    ) -> AgentType:
        """
        Master Agent: Classify if query is generic or fashion-related

        Returns:
            "generic" or "fashion"
        """
        try:
            classification_prompt = f"""You are a query classifier for a fashion AI assistant.
            Classify the following user query as either "generic" or "fashion".

            Generic queries: ONLY simple greetings (hi, hello), thank you, goodbye, etc.

            Fashion queries: ANY of the following:
            - **Questions about clothes, colors, styles, outfits, fashion advice**
            - **Questions about images (analyze, describe, show, tell me about images)**
            - **Requests to analyze, describe, or explain uploaded images**
            - **Questions about fabrics, patterns, materials**
            - **Any mention of "images", "photos", "pictures", "analysis", "uploaded"**
            - **Fashion recommendations or suggestions**

            IMPORTANT: If the user mentions "images", "pictures", "analysis", "analyze", "describe" or asks about uploaded content, classify as "fashion".

            Respond with ONLY one word: "generic" or "fashion"
            """

            content: List[ChatCompletionContentPartParam] = [
                {"type": "text", "text": classification_prompt},
                {"type": "text", "text": user_query},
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

            messages: Iterable[ChatCompletionMessageParam] = [
                {
                    "role": "system",
                    "content": "You are a query classifier. Respond with only 'generic' or 'fashion'.",
                },
                {"role": "user", "content": content},
            ]

            response, _ = await self.openai_service.chat_completion_text(
                messages, max_tokens=10
            )

            classification = response.strip().lower()

            if "fashion" in classification:
                return AgentType.FASHION
            else:
                return AgentType.GENERIC
        except Exception as e:
            return AgentType.FASHION

    async def process_query(
        self,
        user_query: str,
        conversation_history: List[ChatCompletionMessageParam] = [],
        images: Optional[List[BulkImageUploadResult]] = None,
    ) -> ProcessQueryReturnType:
        """
        Main orchestration method: classifies the query and delegates execution.
        """
        if not self.agents:
            raise Exception("Agents not initialized")

        query_agent = await self.classify_query_agent(
            user_query=user_query, images=images
        )

        agent = self.agents.get(query_agent, self.agents.get(AgentType.GENERIC))

        if not agent:
            logger.error(
                f"Failed to find agent. query_agent={query_agent}, Agents={self.agents}"
            )
            raise Exception("Agent not found")

        return await agent.process_query(
            user_query, conversation_history, images=images
        )
