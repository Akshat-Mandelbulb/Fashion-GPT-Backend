from abc import ABC, abstractmethod
from enum import Enum
from typing import List, Optional, TypedDict, final

from openai.types.chat import ChatCompletionMessageParam

from models.image_model import BulkImageUploadResult


@final
class AgentType(Enum):
    GENERIC = "generic"
    FASHION = "fashion"
    FASHION_NO_IMAGES = "fashion_no_images"


class ProcessQueryReturnType(TypedDict):
    answer: str
    tokens_used: int
    images: List[BulkImageUploadResult]
    agent_type: AgentType


class BaseAgent(ABC):
    """Abstract Base Class for all specialized agents."""

    @abstractmethod
    async def process_query(
        self,
        user_query: str,
        conversation_history: List[ChatCompletionMessageParam] = [],
        images: Optional[List[BulkImageUploadResult]] = None,
    ) -> ProcessQueryReturnType:
        """
        Processes a query and returns a structured response.

        Returns:
            Dict: {'answer': str, 'tokens_used': int, 'images': List[Dict], 'agent_type': str}
        """
