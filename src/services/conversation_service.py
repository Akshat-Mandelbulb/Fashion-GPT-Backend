import asyncio
import logging
from typing import List, Optional, Tuple

from motor.motor_asyncio import AsyncIOMotorCollection

from database import get_db
from models.conversations_model import Conversation
from models.image_model import ExtraImageMetadata, Image, ImageMetadata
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

    # Check if conversation exists first (optional, but good for specific error)
    # Or rely on delete_one result.

    messages_collection: AsyncIOMotorCollection = db.get_collection("messages")
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    # Execute deletions in parallel
    _, result = await asyncio.gather(
        messages_collection.delete_many({"conversation_id": conversation_id}),
        conversation_collection.delete_one({"conversation_id": conversation_id}),
    )

    if result.deleted_count > 0:
        logger.info(f"Deleted conversation: {conversation_id}")
        return True

    logger.warning(f"Conversation not found for deletion: {conversation_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=conversation_id)
    )


@time_execution
async def add_conversation_image(
    conversation_id: str, image_data: ImageMetadata, extra_metadata: ExtraImageMetadata
) -> Image:
    """Add an image to a conversation"""
    db = get_db()

    image = Image(
        conversation_id=conversation_id,
        image_id=image_data.image_id,
        filename=image_data.filename,
        original_url=image_data.image_url,
        expiry=extra_metadata.expiry,
        thumbnail_small_url=image_data.thumbnail_small,
        thumbnail_medium_url=image_data.thumbnail_medium,
        thumbnail_large_url=image_data.thumbnail_large,
        description=image_data.description,
        tags=image_data.tags,
        colors=image_data.colors,
        aspect_ratio=extra_metadata.aspect_ratio,
        primary_color=image_data.primary_color,
        shade=image_data.shade,
        fabric=image_data.fabric,
        pattern=image_data.pattern,
    )

    images_collection: AsyncIOMotorCollection = db.get_collection("images")
    conversations_collection: AsyncIOMotorCollection = db.get_collection(
        "conversations"
    )

    await asyncio.gather(
        images_collection.insert_one(image.model_to_dict()),
        conversations_collection.update_one(
            {"conversation_id": conversation_id}, {"$inc": {"image_count": 1}}
        ),
    )

    return image


@time_execution
async def add_conversation_images_bulk(
    conversation_id: str,
    images_data: List[ImageMetadata],
    extra_metadata_list: List[ExtraImageMetadata],
) -> List[Image]:
    """Add multiple images to a conversation in bulk"""
    if not images_data:
        return []

    db = get_db()
    images_collection: AsyncIOMotorCollection = db.get_collection("images")
    conversations_collection: AsyncIOMotorCollection = db.get_collection(
        "conversations"
    )

    images_to_insert = []
    for image_data, extra_metadata in zip(images_data, extra_metadata_list):
        image = Image(
            conversation_id=conversation_id,
            image_id=image_data.image_id,
            filename=image_data.filename,
            original_url=image_data.image_url,
            expiry=extra_metadata.expiry,
            thumbnail_small_url=image_data.thumbnail_small,
            thumbnail_medium_url=image_data.thumbnail_medium,
            thumbnail_large_url=image_data.thumbnail_large,
            description=image_data.description,
            tags=image_data.tags,
            colors=image_data.colors,
            aspect_ratio=extra_metadata.aspect_ratio,
            primary_color=image_data.primary_color,
            shade=image_data.shade,
            fabric=image_data.fabric,
            pattern=image_data.pattern,
        )
        images_to_insert.append(image)

    if images_to_insert:
        await asyncio.gather(
            images_collection.insert_many(
                [img.model_to_dict() for img in images_to_insert]
            ),
            conversations_collection.update_one(
                {"conversation_id": conversation_id},
                {"$inc": {"image_count": len(images_to_insert)}},
            ),
        )

    return images_to_insert
