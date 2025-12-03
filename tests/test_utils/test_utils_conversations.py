from typing import Optional

from src.models.conversations_model import Conversation

ID_PREFIX = "_mock_id_"


def create_mock_conversation(_idSuffix: int, title: Optional[str]):
    conversation = Conversation()

    id = ID_PREFIX + str(_idSuffix)
    conversation._id = id
    if title:
        conversation.title = title
    return conversation
