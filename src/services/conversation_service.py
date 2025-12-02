from pymongo.collection import Collection

from database import get_db
from models.conversations_model import Conversation, ConversationCreate


class ConversationService:
    def __init__(self) -> None:
        pass

    def create_conversation(self, conversation: ConversationCreate):
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection = db["conversations"]
            new_conversation = Conversation(
                title=conversation.title, designerId=conversation.designerId
            )
            result = conversation_collection.insert_one(new_conversation.toDict())
            updatedResult = {**new_conversation.toDict()}
            return updatedResult
        except Exception as e:
            raise e
