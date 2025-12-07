import asyncio
import logging
from typing import Dict, List, Optional, Tuple, cast

import pymongo
from motor.motor_asyncio import AsyncIOMotorCollection
from openai.types.chat import ChatCompletionMessageParam

from database import get_db
from models.conversations_model import Conversation
from models.message_model import Message, MessageRole
from orchestrator.master_orchestrator import MasterOrchestrator
from services import conversation_service
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


async def add_conversation_message(text: str, conversation_id: Optional[str] = None) -> Tuple[Message, Message]:
    """
    Adds a message to a conversation and generates a response.

    Args:
        text (str): The user's message text.
        conversation_id (Optional[str]): The ID of the conversation. If None, a new conversation is created.

    Returns:
        Message: The assistant's response message.
    """
    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    # 1. Initialize conversation to None (or a sentinel value)
    conversation = None
    isNewCollection = False

    if conversation_id is not None:
        # 2. Attempt to find the existing conversation
        conversation_dict = await conversation_collection.find_one(filter={"_id": conversation_id})

        if conversation_dict is not None:
            # 3. If found, load it
            conversation = Conversation.from_document(conversation_dict)

    # 4. If conversation is still None (either conversation_id was None, or lookup failed)
    if conversation is None:
        # 5. Create a new conversation
        logger.info("Creating new conversation for message.")
        conversation = await conversation_service.create_conversation()
        conversation_id = conversation._id
        isNewCollection = True

    new_message = Message(
        conversation_id=conversation_id, role=MessageRole.USER.value, text=text
    )

    previous_messages: List[Message] = []

    if not isNewCollection:
        previous_messages, _ = await get_conversation_messages(conversation_id or "")

    conversation_history: List[ChatCompletionMessageParam] = [
        cast(ChatCompletionMessageParam, {"role": message.role.value, "content": message.text})
        for message in previous_messages[-10:]
    ]

    orchestrator = MasterOrchestrator(conversation_id)

    logger.info(f"Processing query for conversation: {conversation_id}")

    response = await orchestrator.process_query(text, conversation_history)

    response_message = Message(conversation_id=conversation_id, role=MessageRole.ASSISTANT.value, text=response["answer"])

    messages_collection: AsyncIOMotorCollection = db.get_collection("messages")
    await asyncio.gather(
        messages_collection.insert_many(message.model_to_dict(_id_check=False) for message in [new_message, response_message]),
        # Update conversation message count in db
        conversation_collection.update_one(
            {"_id": conversation_id},
            {"$inc": {"message_count": 2}}
        )
    )
    logger.info("Messages saved to database.")

    return new_message, response_message


async def get_conversation_messages(conversation_id: str, limit: int = 30, offset: int = 0) -> Tuple[List[Message], int]:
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
        limit=limit,
        skip=offset,
        sort=[("created_at", pymongo.ASCENDING)],
    )

    total_messages = await messages_collection.count_documents({"conversation_id": conversation_id})

    message_list: List[Message] = []

    async for document in cursor:
        message = Message.from_document(document)
        message_list.append(message)

    return message_list, total_messages
