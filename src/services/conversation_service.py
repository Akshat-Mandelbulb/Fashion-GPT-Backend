from typing import Any, Dict, List

from pymongo.collection import Collection

from database import get_db
from models.conversations_model import Conversation, ConversationCreate


class ConversationService:
    def __init__(self) -> None:
        pass

    def get_conversations(self, limit: int, offset: int) -> List[Dict[str, Any]]:
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection: Collection = db["conversations"]

            cursor = conversation_collection.find(filter={}, skip=offset, limit=limit)

            conversations_list: List[Dict[str, Any]] = []

            for document in cursor:
                # 1. Convert the raw PyMongo document (dict/SON) into a MongoEngine instance.
                # This handles BSON types (like ObjectId) correction and field mapping.
                convo_instance: Conversation = Conversation.from_document(document)

                # 2. Convert the MongoEngine instance to a clean, serializable dictionary.
                # This calls your custom .toDict() method, which should handle the _id -> id conversion.
                conversations_list.append(convo_instance.toDict())

            return conversations_list

        except Exception as e:
            raise e

    def get_conversation_by_id(self, id: str) -> Dict[str, Any]:
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection: Collection = db["conversations"]

            document = conversation_collection.find_one(filter={"id": id})

            if document:
                return Conversation.from_document(document).toDict()

            raise Exception("Conversation not found")
        except Exception as e:
            raise e

    def create_conversation(self, conversation: ConversationCreate):
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection = db["conversations"]
            new_conversation = Conversation(
                title=conversation.title, designerId=conversation.designerId
            )
            conversation_collection.insert_one(new_conversation.toDict(_idCheck=False))
            updatedResult = {**new_conversation.toDict()}
            return updatedResult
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
