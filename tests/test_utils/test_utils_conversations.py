from typing import Optional

from models.conversations_model import Conversation

ID_PREFIX = "_mock_id_"


def create_mock_conversation(_id_suffix: int, title: Optional[str]):
    conversation = Conversation()

    id = ID_PREFIX + str(_id_suffix)
    conversation._id = id
    if title:
        conversation.title = title
    return conversation
