import asyncio
import logging
from typing import List, Optional, Tuple

from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo import UpdateOne

from database import get_db
from models.conversations_model import Conversation
from utils.constants import ErrorMessages
from utils.decorators import time_execution
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


@time_execution
async def get_conversations(limit: int, offset: int) -> Tuple[List[Conversation], int]:
    """
    Retrieves a list of conversations with pagination.

    Args:
        limit (int): The maximum number of conversations to return.
        offset (int): The number of conversations to skip.

    Returns:
        Tuple[List[Conversation], int]: A tuple containing the list of conversations and the total count.
    """
    db = get_db()

    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    num_of_documents = await conversation_collection.count_documents({})

    # If there are no documents
    if num_of_documents == 0:
        logger.info("No conversations found")
        return [], 0

    if offset > num_of_documents:
        logger.warning(
            f"Offset {offset} is out of range. Total documents: {num_of_documents}"
        )
        return [], 0

    # Find conversations with pagination
    cursor = conversation_collection.find(skip=offset, limit=limit).sort(
        "updated_at", -1
    )

    documents = await cursor.to_list(length=limit)
    conversation_list = [Conversation.from_document(doc) for doc in documents]

    return conversation_list, num_of_documents


@time_execution
async def get_conversation_by_id(conversation_id: str) -> Conversation:
    """
    Retrieves a specific conversation by its ID.

    Args:
        conversation_id (str): The ID of the conversation.

    Returns:
        Conversation: The conversation object.
    """
    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    document = await conversation_collection.find_one(
        {"conversation_id": conversation_id}
    )

    if document:
        return Conversation.from_document(document)

    logger.warning(f"Conversation not found: {conversation_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=conversation_id)
    )


@time_execution
async def create_conversation(
    title: Optional[str] = None, designer_id: Optional[str] = None
) -> Conversation:
    """
    Creates a new conversation.

    Args:
        title (Optional[str]): The title of the conversation.
        designer_id (Optional[str]): The ID of the designer associated with the conversation.

    Returns:
        Conversation: The created conversation object.
    """
    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    new_conversation = Conversation(title=title, designer_id=designer_id)

    await conversation_collection.insert_one(new_conversation.model_to_dict())

    logger.info(f"Created new conversation: {new_conversation.conversation_id}")
    return new_conversation


@time_execution
async def delete_conversation(conversation_id: str) -> bool:
    """
    Deletes a conversation by its ID.

    Args:
        conversation_id (str): The ID of the conversation to delete.

    Returns:
        bool: True if the conversation was deleted, False otherwise.
    """
    db = get_db()

    async def _background_delete_task():
        messages_collection = db.get_collection("messages")
        images_collection = db.get_collection("images")

        messages_cursor = messages_collection.find(
            {"conversation_id": conversation_id}, {"images": 1}
        )
        messages = await messages_cursor.to_list(length=None)

        image_id_dict: dict[str, int] = {}

        for msg in messages:
            images = msg.get("images", [])
            for img_id in images:
                image_id_dict[img_id] = image_id_dict.get(img_id, 0) + 1

        if image_id_dict:
            operations = [
                UpdateOne(
                    {"image_id": key}, {"$inc": {"image_reference_count": -count}}
                )
                for key, count in image_id_dict.items()
            ]
            await images_collection.bulk_write(operations)

        await messages_collection.delete_many({"conversation_id": conversation_id})

    asyncio.create_task(_background_delete_task())

    conversation_collection = db.get_collection("conversations")
    result = await conversation_collection.delete_one(
        {"conversation_id": conversation_id}
    )

    if result.deleted_count > 0:
        logger.info(f"Deleted conversation: {conversation_id}")
        return True

    logger.warning(f"Conversation not found for deletion: {conversation_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=conversation_id)
    )
