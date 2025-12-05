from typing import Awaitable, Dict, Iterable, List, Optional

from openai.types.chat import ChatCompletionMessageParam

from agents.base_agent import AgentType, BaseAgent, ProcessQueryReturnType
from agents.fashion_agent import FashionAgent
from agents.generic_agent import GenericAgent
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
            AgentType.FASHION: FashionAgent(openai_service=self.openai_service, conversation_id=conversation_id)
        }

    async def classify_query_agent(self, user_query: str) -> AgentType:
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

            messages: Iterable[ChatCompletionMessageParam] = [
                {"role": "system", "content": "You are a query classifier. Respond with only 'generic' or 'fashion'."},
                {"role": "user", "content": classification_prompt}
            ]

            response, _ = await self.openai_service.chat_completion_text(messages, max_tokens=10)

            classification = response.strip().lower()

            if "fashion" in classification:
                return AgentType.FASHION
            else:
                return AgentType.GENERIC
        except Exception as e:
            return AgentType.FASHION

    async def process_query(self, user_query: str, conversation_history: List[ChatCompletionMessageParam] = []) -> ProcessQueryReturnType:
        """
        Main orchestration method: classifies the query and delegates execution.
        """
        query_agent = await self.classify_query_agent(user_query=user_query)

        agent = self.agents.get(query_agent) or self.agents[AgentType.GENERIC]

        return await agent.process_query(user_query, conversation_history)
