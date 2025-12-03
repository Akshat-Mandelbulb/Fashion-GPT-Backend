from typing import Optional

from src.models.message_model import Message


def create_mock_message(
    conversationId: str,
    text: str,
    _id: Optional[str] = None,
) -> Message:
    message = Message(conversationId=conversationId, text=text)
    if _id:
        message._id = _id
    return message
