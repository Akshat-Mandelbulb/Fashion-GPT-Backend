from typing import Optional

from models.message_model import Message


def create_mock_message(
    conversation_id: str,
    query: str,
    _id: Optional[str] = None,
) -> Message:
    message = Message(conversation_id=conversation_id, text=query)
    if _id:
        message._id = _id
    return message
