import asyncio
import logging
from typing import Dict, List, Optional, Tuple, cast

import pymongo
from motor.motor_asyncio import AsyncIOMotorCollection
from openai.types.chat import ChatCompletionMessageParam
from werkzeug.datastructures import FileStorage

from agents.summarizer_agent import SummarizerAgent
from database import get_db
from models.conversations_model import Conversation
from models.image_model import BulkImageUploadResult, BulkUploadStatus
from models.message_model import Message, MessageResponse, MessageRole
from orchestrator.master_orchestrator import MasterOrchestrator
from services import conversation_service
from services.images_service import ImagesService
from utils.constants import ErrorMessages
from utils.datetime import getCurrentEpochInUTC
from utils.decorators import time_execution
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


@time_execution
async def add_conversation_message(
    text: str,
    conversation_id: Optional[str] = None,
    files: Optional[List[FileStorage]] = None,
) -> Tuple[MessageResponse, MessageResponse, Optional[Conversation]]:
    """
    Adds a message to a conversation and generates a response.

    Args:
        text (str): The user's message text.
        conversation_id (Optional[str]): The ID of the conversation. If None, a new conversation is created.
        files (Optional[List[FileStorage]]): List of files to be uploaded.

    Returns:
        Tuple[Message, Message]: The user's message and the assistant's response message.
    """
    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    # 1. Initialize conversation to None (or a sentinel value)
    conversation = None
    isNewConversation = False

    if conversation_id is not None:
        # 2. Attempt to find the existing conversation
        conversation_dict = await conversation_collection.find_one(
            filter={"conversation_id": conversation_id}
        )

        if conversation_dict is not None:
            # 3. If found, load it
            conversation = Conversation.from_document(conversation_dict)

    # 4. If conversation is still None (either conversation_id was None, or lookup failed)
    if conversation is None:
        # 5. Create a new conversation
        logger.info("Creating new conversation for message.")
        conversation = await conversation_service.create_conversation()
        conversation_id = conversation.get_id()
        isNewConversation = True

    images: List[BulkImageUploadResult] = []

    if files is not None and len(files) > 0:
        assert conversation_id is not None
        upload_response = await ImagesService.upload_and_analyse_images(
            files, conversation
        )
        images = [
            result
            for result in upload_response.results
            if result.status == BulkUploadStatus.SUCCESS
        ]

    previous_messages: List[MessageResponse] = []

    if not isNewConversation:
        previous_messages_raw = await get_conversation_messages(
            conversation_id or "",
            conversation_exist=True,
            limit=20,
            sort_order="desc",
        )
        # Reverse to put back in chronological order for the agent context
        previous_messages_raw.reverse()
        previous_messages = previous_messages_raw

    conversation_history: List[ChatCompletionMessageParam] = [
        cast(
            ChatCompletionMessageParam,
            {"role": message.role.value, "content": message.text},
        )
        for message in previous_messages[-10:]
    ]

    orchestrator = await MasterOrchestrator.create(conversation_id)

    logger.info(f"Processing query for conversation: {conversation_id}")

    processed_query = await orchestrator.process_query(
        text, conversation_history, images=images
    )

    new_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.USER.value,
        text=text,
        images=[img.image.image_id for img in images if img.image is not None],
        agent_type=processed_query.agent_type.value,
    )

    response_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT.value,
        text=processed_query.answer,
        images=[img.image_id for img in processed_query.images],
        tokens_used=processed_query.tokens_used,
        agent_type=processed_query.agent_type.value,
    )

    update_image_reference_count: Dict[str, int] = {}

    for img in processed_query.images:
        update_image_reference_count[img.image_id] = (
            update_image_reference_count.get(img.image_id, 0) + 1
        )

    update_conversation_ops: Dict[str, Dict[str, int | str]] = {
        "$inc": {
            "message_count": 2,
            "image_count": len(images) + len(processed_query.images),
        },
        "$set": {"updated_at": getCurrentEpochInUTC()},
    }

    # Update local conversation object to reflect DB changes and ensure returned object is up-to-date
    conversation.message_count += 2
    conversation.image_count += len(images)
    conversation.updated_at = getCurrentEpochInUTC()

    if isNewConversation:
        summarizer = SummarizerAgent()
        summary = await summarizer.process_query(
            text, processed_query.answer, images=images
        )
        conversation.title = summary
        asyncio.gather(
            conversation_collection.update_one(
                {"conversation_id": conversation_id}, {"$set": {"title": summary}}
            )
        )

    messages_collection: AsyncIOMotorCollection = db.get_collection("messages")

    # Perform updates concurrently with error handling
    results = await asyncio.gather(
        ImagesService.update_reference_counts(update_image_reference_count),
        messages_collection.insert_many(
            message.model_to_dict() for message in [new_message, response_message]
        ),
        conversation_collection.update_one(
            {"conversation_id": conversation_id}, update_conversation_ops
        ),
        return_exceptions=True,  # Don't fail entire operation if one fails
    )

    # Check results and log any errors
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            operation_names = [
                "Image reference count update",
                "Message insertion",
                "Conversation update",
            ]
            logger.error(f"{operation_names[i]} failed: {str(result)}", exc_info=result)
            # For critical operations like message insertion, you might want to rollback
            if i == 1:  # Message insertion failed
                raise Exception(f"Failed to save messages: {str(result)}")

    logger.info("Messages saved to database: ", response_message.model_to_dict())

    response: Tuple[MessageResponse, MessageResponse, Optional[Conversation]] = (
        new_message.to_message_response([img.image for img in images if img.image]),
        response_message.to_message_response([img for img in processed_query.images]),
        conversation if isNewConversation else None,
    )

    return response


@time_execution
async def get_conversation_messages(
    conversation_id: str,
    conversation_exist: Optional[bool] = None,
    limit: Optional[int] = None,
    offset: int = 0,
    sort_order: str = "asc",
) -> List[MessageResponse]:
    """
    Retrieves messages for a specific conversation.

    Args:
        conversation_id (str): The ID of the conversation.
        conversation_exist (Optional[bool]): Optimization flag if we already know conversation exists.
        limit (Optional[int]): The number of messages to retrieve.
        offset (int): The offset for pagination.
        sort_order (str): "asc" or "desc".

    Returns:
        List[Message]: A list of message objects.
    """
    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    if not conversation_exist:
        conversation = await conversation_collection.find_one(
            filter={"conversation_id": conversation_id}
        )

        if conversation is None:
            logger.warning(f"Conversation not found: {conversation_id}")
            raise ResourceNotFoundError(
                f"Conversation with ID {conversation_id} not found."
            )

    messages_collection: AsyncIOMotorCollection = db.get_collection("messages")

    sort_direction = pymongo.ASCENDING if sort_order == "asc" else pymongo.DESCENDING
    cursor = messages_collection.find(
        {"conversation_id": conversation_id},
        sort=[("created_at", sort_direction)],
    )

    if offset > 0:
        cursor.skip(offset)
    if limit is not None:
        cursor.limit(limit)

    documents = await cursor.to_list(length=limit)
    messages = [Message.from_document(doc) for doc in documents]

    # Helper to extract image ID safely
    # 1. Collect all image IDs
    all_image_ids = []
    for msg in messages:
        if msg.images:
            all_image_ids.extend(msg.images)

    # 2. Fetch all images using map helper
    image_map = {}
    if all_image_ids:
        image_map = await ImagesService.get_images_map_by_ids(all_image_ids)

    # 3. Convert to MessageResponse
    message_responses = []
    for msg in messages:
        msg_images = []
        if msg.images:
            for img_id in msg.images:
                if img_id in image_map:
                    msg_images.append(image_map[img_id])
                else:
                    logger.warning(
                        f"Image {img_id} found in message {msg.message_id} but not in database."
                    )

        message_responses.append(msg.to_message_response(msg_images))

    return message_responses


@time_execution
async def delete_message_by_id(message_id: str) -> bool:
    db = get_db()

    messages_collection = db.get_collection("messages")
    result = await messages_collection.delete_one({"message_id": message_id})

    if result.deleted_count > 0:
        logger.info(f"Deleted message: {message_id}")
        return True

    logger.warning(f"Message not found for deletion: {message_id}")
    raise ResourceNotFoundError(ErrorMessages.RESOURCE_NOT_FOUND.format(id=message_id))


@time_execution
async def delete_messages_by_conversation(conversation_id: str):
    db = get_db()
    messages_collection = db.get_collection("messages")
    await messages_collection.delete_many({"conversation_id": conversation_id})


@time_execution
async def get_image_ids_by_conversation(conversation_id: str) -> dict[str, int]:
    """
    Retrieves the image IDs and their counts for a specific conversation.

    Args:
        conversation_id (str): The ID of the conversation.

    Returns:
        dict[str, int]: A dictionary where keys are image IDs and values are their counts.
    """
    db = get_db()
    messages_collection = db.get_collection("messages")
    # Projection for performance: only fetch 'images' field
    cursor = messages_collection.find(
        {"conversation_id": conversation_id}, {"images": 1}
    )

    image_counts: dict[str, int] = {}

    async for msg in cursor:
        for img_id in msg.get("images", []):
            image_counts[img_id] = image_counts.get(img_id, 0) + 1
    return image_counts
