from typing import Any, Dict, List, Optional, Tuple

from pymongo.collection import Collection

from database import get_db
from models.conversations_model import Conversation


def get_conversations(limit: int, offset: int) -> Tuple[List[Conversation], int]:
    db = get_db()
    try:
        if db is None:
            raise Exception("Database connection is not available.")

        conversation_collection: Collection = db["conversations"]

        num_of_documents = conversation_collection.count_documents({})

        # If there are no documents or offset is greater than the number of documents
        if num_of_documents == 0 or offset > num_of_documents:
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
        raise e


def get_conversation_by_id(id: str) -> Conversation:
    db = get_db()
    try:
        if db is None:
            raise Exception("Database connection is not available.")

        conversation_collection = db["conversations"]

        document = conversation_collection.find_one({"_id": id})

        if document:
            return Conversation.from_document(document)

        raise Exception("Conversation not found")
    except Exception as e:
        raise e


def create_conversation(
    title: Optional[str] = None, designerId: Optional[str] = None
) -> Conversation:
    db = get_db()
    try:
        if db is None:
            raise Exception("Database connection is not available.")

        conversation_collection = db["conversations"]
        new_conversation = Conversation(title=title, designerId=designerId)
        conversation_collection.insert_one(new_conversation.toDict(_idCheck=False))
        return new_conversation
    except Exception as e:
        raise e


def delete_conversation(id: str) -> bool:
    db = get_db()
    try:
        if db is None:
            raise Exception("Database connection is not available.")

        messages_collection = db["messages"]
        messages_collection.delete_many({"conversationId": id})

        conversation_collection = db["conversations"]
        result = conversation_collection.delete_one({"_id": id})

        if result.deleted_count > 0:
            return True

        raise Exception("No conversation found")
    except Exception as e:
        raise e
