from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, final

from openai import AsyncStream
from openai.types.chat import ChatCompletionChunk, ChatCompletionMessageParam

from models.image_model import BulkImageUploadResult, Image


@final
class AgentType(Enum):
    GENERIC = "generic"
    FASHION = "fashion"
    FASHION_NO_IMAGES = "fashion_no_images"


@dataclass
class ProcessQueryReturnType:
    result: AsyncStream[ChatCompletionChunk]
    images: List[Image]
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
