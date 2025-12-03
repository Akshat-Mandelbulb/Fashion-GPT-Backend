from typing import Optional

from src.models.conversations_model import Conversation


def create_mock_conversation(_idSuffix: int, title: Optional[str]):
    conversation = Conversation()
    conversation._id = "_mock_id_" + str(_idSuffix)
    if title:
        conversation.title = title
    return conversation
