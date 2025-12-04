import logging
from typing import Any, Dict, List, Optional, Tuple

from pymongo.collection import Collection

from database import get_db
from models.conversations_model import Conversation

logger = logging.getLogger(__name__)


def get_conversations(limit: int, offset: int) -> Tuple[List[Conversation], int]:
    """
    Retrieves a list of conversations with pagination.

    Args:
        limit (int): The maximum number of conversations to return.
        offset (int): The number of conversations to skip.

    Returns:
        Tuple[List[Conversation], int]: A tuple containing the list of conversations and the total count.
    """
    db = get_db()
    try:
        if db is None:
            logger.error("Database connection is not available.")
            raise Exception("Database connection is not available.")

        conversation_collection: Collection = db["conversations"]

        num_of_documents = conversation_collection.count_documents({})

        # If there are no documents or offset is greater than the number of documents
        if num_of_documents == 0:
            logger.info("No conversations found")
            return [], 0

        if(offset > num_of_documents):
            logger.info("Offset out of range.")
            return [], 0

        # Find conversations with pagination
        cursor = conversation_collection.find(skip=offset, limit=limit)

        conversation_list: List[Conversation] = []

        # Convert cursor to list of Conversation objects
        for document in cursor:
            conversation_instance = Conversation.from_document(document)
            conversation_list.append(conversation_instance)

        return conversation_list, num_of_documents

    except Exception as e:
        logger.error(f"Error in get_conversations: {str(e)}", exc_info=True)
        raise e


def get_conversation_by_id(id: str) -> Conversation:
    """
    Retrieves a specific conversation by its ID.

    Args:
        id (str): The ID of the conversation.

    Returns:
        Conversation: The conversation object.
    """
    db = get_db()
    try:
        if db is None:
            logger.error("Database connection is not available.")
            raise Exception("Database connection is not available.")

        conversation_collection = db["conversations"]

        document = conversation_collection.find_one({"_id": id})

        if document:
            return Conversation.from_document(document)

        logger.warning(f"Conversation not found: {id}")
        raise Exception("Conversation not found")
    except Exception as e:
        logger.error(f"Error in get_conversation_by_id: {str(e)}", exc_info=True)
        raise e


def create_conversation(
    title: Optional[str] = None, designerId: Optional[str] = None
) -> Conversation:
    """
    Creates a new conversation.

    Args:
        title (Optional[str]): The title of the conversation.
        designerId (Optional[str]): The ID of the designer associated with the conversation.

    Returns:
        Conversation: The created conversation object.
    """
    db = get_db()
    try:
        if db is None:
            logger.error("Database connection is not available.")
            raise Exception("Database connection is not available.")

        conversation_collection = db["conversations"]
        new_conversation = Conversation(title=title, designerId=designerId)
        conversation_collection.insert_one(new_conversation.toDict(_idCheck=False))
        logger.info(f"Created new conversation: {new_conversation._id}")
        return new_conversation
    except Exception as e:
        logger.error(f"Error in create_conversation: {str(e)}", exc_info=True)
        raise e


def delete_conversation(id: str) -> bool:
    """
    Deletes a conversation by its ID.

    Args:
        id (str): The ID of the conversation to delete.

    Returns:
        bool: True if the conversation was deleted, False otherwise.
    """
    db = get_db()
    try:
        if db is None:
            logger.error("Database connection is not available.")
            raise Exception("Database connection is not available.")

        messages_collection = db["messages"]
        messages_collection.delete_many({"conversationId": id})

        conversation_collection = db["conversations"]
        result = conversation_collection.delete_one({"_id": id})

        if result.deleted_count > 0:
            logger.info(f"Deleted conversation: {id}")
            return True

        logger.warning(f"Conversation not found for deletion: {id}")
        raise Exception("No conversation found")
    except Exception as e:
        logger.error(f"Error in delete_conversation: {str(e)}", exc_info=True)
        raise e
