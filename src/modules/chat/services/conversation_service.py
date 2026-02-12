import logging
from typing import List, Optional, Tuple, cast

from modules.chat.models.conversations_model import Conversation
from shared.utils.constants import ErrorMessages
from shared.utils.decorators import time_execution
from shared.utils.exceptions import ResourceNotFoundError
from shared.utils.mongo_utils import Mongo, MongoCollections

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
    num_of_documents = await Mongo.count_documents(
        collection_name=MongoCollections.CONVERSATIONS,
        filters={"is_deleted": {"$ne": True}},
    )

    # If there are no documents
    if num_of_documents == 0:
        logger.info("No conversations found")
        return [], 0

    if offset > num_of_documents:
        logger.warning(
            f"Offset {offset} is out of range. Total documents: {num_of_documents}"
        )
        return [], 0

    documents = await Mongo.find(
        collection_name=MongoCollections.CONVERSATIONS,
        filters={"is_deleted": {"$ne": True}},
        skip=offset,
        limit=limit,
        sort={"updated_at": -1},
    )
    conversation_list = [Conversation.from_document(doc) for doc in documents or []]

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
    document = await Mongo.find_one(
        collection_name=MongoCollections.CONVERSATIONS,
        filters={"conversation_id": conversation_id, "is_deleted": {"$ne": True}},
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
    new_conversation = Conversation(title=title, designer_id=designer_id)

    await Mongo.insert_one(
        collection_name=MongoCollections.CONVERSATIONS,
        document=new_conversation.model_to_dict(),
    )

    logger.info(f"Created new conversation: {new_conversation.conversation_id}")
    return new_conversation


@time_execution
async def delete_conversation(conversation_id: str) -> bool:
    result = await Mongo.update_one(
        collection_name=MongoCollections.CONVERSATIONS,
        filters={"conversation_id": conversation_id},
        update={"$set": {"is_deleted": True}},
    )

    if result.modified_count == 0:
        logger.warning(f"Conversation not found: {conversation_id}")
        raise ResourceNotFoundError(f"Conversation {conversation_id} not found")

    logger.info(f"Deleted conversation record: {conversation_id}")
    return True


@time_execution
async def get_conversation_title(conversation_id: str) -> Optional[str]:
    conversation = await Mongo.find_one(
        collection_name=MongoCollections.CONVERSATIONS,
        filters={"conversation_id": conversation_id, "is_deleted": {"$ne": True}},
        projection={"title": 1, "_id": 0},
    )

    if not conversation:
        return None

    return cast(str, conversation["title"])
