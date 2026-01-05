import asyncio
import logging
from typing import List, Optional, Tuple, cast

from motor.motor_asyncio import AsyncIOMotorCollection

from database import get_db
from modules.chat.models.conversations_model import Conversation
from modules.chat.services.messages_service import (
    delete_messages_by_conversation,
    get_image_ids_by_conversation,
)
from modules.images.services.images_service import ImagesService
from shared.utils.constants import ErrorMessages
from shared.utils.decorators import time_execution
from shared.utils.exceptions import ResourceNotFoundError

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
    db = get_db()
    conversation_collection = db.get_collection("conversations")

    result = await conversation_collection.delete_one(
        {"conversation_id": conversation_id}
    )

    if result.deleted_count == 0:
        logger.warning(f"Conversation not found: {conversation_id}")
        raise ResourceNotFoundError(f"Conversation {conversation_id} not found")

    async def _background_cleanup():
        try:
            image_counts = await get_image_ids_by_conversation(conversation_id)

            if image_counts:
                await ImagesService.update_reference_counts(image_counts, False)

            await delete_messages_by_conversation(conversation_id)
            logger.info(f"Background cleanup finished for: {conversation_id}")
        except Exception as e:
            logger.error(f"Failed background cleanup for {conversation_id}: {e}")

    asyncio.create_task(_background_cleanup())

    logger.info(f"Deleted conversation record: {conversation_id}")
    return True


@time_execution
async def get_conversation_title(conversation_id: str) -> Optional[str]:
    db = get_db()

    conversations_collection = db.get_collection("conversations")

    conversation = await conversations_collection.find_one(
        filter={"conversation_id": conversation_id}, projection={"title": 1, "_id": 0}
    )

    if not conversation:
        return None

    return cast(str, conversation["title"])
