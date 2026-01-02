import asyncio
import json
import logging
from typing import Dict, List, Optional

import pymongo
from motor.motor_asyncio import AsyncIOMotorCollection
from openai.types.chat import (
    ChatCompletionMessageParam,
)

from agents.summarizer_agent import SummarizerAgent
from database import get_db
from models.conversations_model import Conversation
from models.image_model import BulkImageUploadResult, BulkUploadStatus, FilePayload
from models.message_model import Message, MessageResponse, MessageRole
from orchestrator.master_orchestrator import MasterOrchestrator
from services import conversation_service
from services.conversation_context_service import ConversationContextService
from services.images_service import ImagesService
from utils.constants import ErrorMessages
from utils.datetime import getCurrentEpochInUTC
from utils.decorators import time_execution
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


async def _internal_stream_add_conversation_message(
    text: str,
    conversation_id: Optional[str] = None,
    files: Optional[List[FilePayload]] = None,
):
    yield f"data: {json.dumps({'type': 'status', 'data': 'Initializing...'})}\n\n"

    db = get_db()
    conversation_collection: AsyncIOMotorCollection = db.get_collection("conversations")

    conversation = None
    isNewConversation = False

    if conversation_id is not None:
        conversation_dict = await conversation_collection.find_one(
            filter={"conversation_id": conversation_id}
        )

        if conversation_dict is not None:
            conversation = Conversation.from_document(conversation_dict)

    if conversation is None:
        yield f"data: {json.dumps({'type': 'status', 'data': 'Creating Conversation...'})}\n\n"
        conversation = await conversation_service.create_conversation()
        conversation_id = conversation.get_id()
        isNewConversation = True

    images: List[BulkImageUploadResult] = []

    if files is not None and len(files) > 0:
        assert conversation_id is not None
        yield f"data: {json.dumps({'type': 'status', 'data': 'Initializing Image Upload...'})}\n\n"
        bulk_upload_response = ImagesService.stream_upload_and_analyse_images(
            files, conversation
        )
        async for upload_response in bulk_upload_response:
            yield f"data: {json.dumps({'type': 'status', 'data': str(len(upload_response.results) - upload_response.failed) + ' Images Processed Successfully'})}\n\n"
            images = [
                result
                for result in upload_response.results
                if result.status == BulkUploadStatus.SUCCESS
            ]

    context_task = None
    if not isNewConversation:
        context_task = asyncio.create_task(
            ConversationContextService.get_conversation_context(conversation.get_id())
        )

    orchestrator = await MasterOrchestrator.create(conversation_id)
    context: List[ChatCompletionMessageParam] = (
        await context_task if context_task else []
    )

    yield f"data: {json.dumps({'type': 'status', 'data': 'Processing Query...'})}\n\n"
    processed_query = await orchestrator.process_query(
        text, conversation_history=context, images=images
    )

    response_text = ""
    prompt_tokens_used: Optional[int] = None
    response_tokens_used: Optional[int] = None
    async for chunk in processed_query.result:
        if chunk.usage:
            prompt_tokens_used = chunk.usage.prompt_tokens
            response_tokens_used = chunk.usage.completion_tokens

        if chunk.choices and len(chunk.choices) > 0:
            delta = chunk.choices[0].delta
            content = delta.content if delta else None
            if content:
                response_text += content
                yield f"data: {json.dumps({'type': 'content', 'data': content})}\n\n"

    new_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.USER.value,
        text=text,
        images=[img.image.image_id for img in images if img.image is not None],
        agent_type=processed_query.agent_type.value,
        tokens_used=prompt_tokens_used,
    )

    response_message = Message(
        conversation_id=conversation_id,
        role=MessageRole.ASSISTANT.value,
        text=response_text,
        images=[img.image_id for img in processed_query.images],
        tokens_used=response_tokens_used,
        agent_type=processed_query.agent_type.value,
    )

    update_image_reference_count: Dict[str, int] = {}

    for img in processed_query.images:
        update_image_reference_count[img.image_id] = (
            update_image_reference_count.get(img.image_id, 0) + 1
        )

    conversation.message_count += 2
    conversation.image_count += len(images) + len(processed_query.images)
    conversation.updated_at = getCurrentEpochInUTC()

    update_conversation_ops: Dict[str, Dict[str, int | str]] = {
        "$set": {
            "updated_at": conversation.updated_at,
            "message_count": conversation.message_count,
            "image_count": conversation.image_count,
        },
    }

    if isNewConversation:
        summarizer = SummarizerAgent()
        summary = await summarizer.process_query(text, response_text, images=images)
        conversation.title = summary
        update_conversation_ops["$set"]["title"] = summary
        yield f"data: {json.dumps({'type': 'conversation', 'data': conversation.model_to_dict()})}\n\n"

    async def _background_persistence():
        try:
            messages_collection = db.get_collection("messages")

            asyncio.create_task(
                ConversationContextService.summarize_with_new_messages(
                    conversation, new_message, response_message
                )
            )

            results = await asyncio.gather(
                ImagesService.update_reference_counts(update_image_reference_count),
                messages_collection.insert_many(
                    message.model_to_dict()
                    for message in [new_message, response_message]
                ),
                conversation_collection.update_one(
                    {"conversation_id": conversation_id}, update_conversation_ops
                ),
                return_exceptions=True,
            )

            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    operation_names = [
                        "Image reference count update",
                        "Message insertion",
                        "Conversation update",
                    ]
                    logger.error(
                        f"Background task {operation_names[i]} failed: {str(result)}",
                        exc_info=result,
                    )
        except Exception as e:
            logger.error(
                f"Background persistence failed completely: {str(e)}", exc_info=True
            )

    asyncio.create_task(_background_persistence())


async def stream_add_conversation_message(
    text: str,
    conversation_id: Optional[str] = None,
    files: Optional[List[FilePayload]] = None,
):
    try:
        async for chunk in _internal_stream_add_conversation_message(
            text, conversation_id, files
        ):
            yield chunk
    except Exception as e:
        logger.error(f"Streaming error: {str(e)}", exc_info=True)
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"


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
