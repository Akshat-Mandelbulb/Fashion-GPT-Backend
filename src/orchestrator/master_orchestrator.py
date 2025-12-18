from typing import Iterable, List, Optional

from openai.types.chat import ChatCompletionContentPartParam, ChatCompletionMessageParam

from agents.base_agent import AgentType, BaseAgent, ProcessQueryReturnType
from agents.fashion_agent import FashionAgent
from agents.generic_agent import GenericAgent
from models.image_model import BulkImageUploadResult
from services.azure_openai_service import AzureOpenAIService


class MasterOrchestrator(BaseAgent):
    """
    Master Agent: Handles all queries, classifies them, and routes them
    to the appropriate specialized sub-agent (GenericAgent or FashionAgent).
    """

    def __init__(self, conversation_id: Optional[str]):
        self.openai_service = AzureOpenAIService()
        self.conversation_id = conversation_id

        self.agents = {
            AgentType.GENERIC: GenericAgent(openai_service=self.openai_service),
            AgentType.FASHION: FashionAgent(
                openai_service=self.openai_service, conversation_id=conversation_id
            ),
        }

    async def classify_query_agent(
        self, user_query: str, images: Optional[List[BulkImageUploadResult]] = None
    ) -> AgentType:
        """
        Master Agent: Classify if query is generic or fashion-related

        Returns:
            "generic" or "fashion"
        """
        try:
            classification_prompt = f"""You are a strict query classifier for a fashion AI.
            Analyze BOTH the text and the image (if provided).

            Respond with 'fashion' ONLY if ALL conditions are met:
            1. The text is asking about fashion, clothes, or style.
            2. The image (if present) contains fashion-related items (clothing, accessories, footwear).
            3. The text and the image are contextually relevant to each other.

            Respond with 'generic' if:
            - The text is not about fashion.
            - The image is NOT fashion-related (e.g., cars, food, documents), even if the text IS about fashion.
            - There is a mismatch between text and image.

            Respond with ONLY one word: 'generic' or 'fashion'.
            """

            content: List[ChatCompletionContentPartParam] = [
                {"type": "text", "text": classification_prompt},
                {"type": "text", "text": user_query},
            ]

            if images is not None:
                for image in images:
                    if image.thumbnail_url:
                        content.append(
                            {
                                "type": "image_url",
                                "image_url": {"url": image.thumbnail_url},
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
        query_agent = await self.classify_query_agent(
            user_query=user_query, images=images
        )

        agent = self.agents.get(query_agent) or self.agents[AgentType.GENERIC]

        return await agent.process_query(
            user_query, conversation_history, images=images
        )
