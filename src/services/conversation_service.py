from typing import Any, Dict, List, Optional, Tuple

from pymongo.collection import Collection

from database import get_db
from models.conversations_model import Conversation


class ConversationService:
    def __init__(self) -> None:
        pass

    def get_conversations(
        self, limit: int, offset: int
    ) -> Tuple[List[Conversation], int]:
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection: Collection = db["conversations"]

            cursor = conversation_collection.find(skip=offset, limit=limit)

            conversation_list: List[Conversation] = []

            for document in cursor:
                conversation_instance = Conversation.from_document(document)
                conversation_list.append(conversation_instance)

            return conversation_list, conversation_collection.count_documents({})

        except Exception as e:
            raise e

    def get_conversation_by_id(self, id: str) -> Conversation:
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
        self, title: Optional[str] = None, designerId: Optional[str] = None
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

    def delete_conversation(self, id: str) -> bool:
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection = db["conversations"]
            result = conversation_collection.delete_one({"_id": id})

            if result.deleted_count > 0:
                return True

            raise Exception("No conversation found")
        except Exception as e:
            raise e
