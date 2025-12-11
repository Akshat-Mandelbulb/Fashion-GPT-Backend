import logging
from typing import List

import pymongo
from motor.motor_asyncio import AsyncIOMotorCollection

from database import get_db
from models.message_model import Message
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


async def get_conversation_messages(conversation_id: str) -> List[Message]:
    """
    Retrieves messages for a specific conversation.

    Args:
        conversation_id (str): The ID of the conversation.
        limit (int): The number of messages to retrieve.
        offset (int): The offset for pagination.

    Returns:
        Tuple[List[Message], int]: A tuple containing a list of message objects and the total count of messages.
    """
    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    conversation = await conversation_collection.find_one(filter={"_id": conversation_id})

    if conversation is None:
        logger.warning(f"Conversation not found: {conversation_id}")
        raise ResourceNotFoundError(f"Conversation with ID {conversation_id} not found.")

    messages_collection: AsyncIOMotorCollection = db.get_collection("messages")

    cursor = messages_collection.find(
        {"conversation_id": conversation_id},
        sort=[("created_at", pymongo.ASCENDING)],
    )

    message_list: List[Message] = []

    async for document in cursor:
        message = Message.from_document(document)
        message_list.append(message)

    return message_list
