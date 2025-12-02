from typing import List

import pymongo

from database import get_db
from models.message_model import Message, MessageRole
from services.conversation_service import ConversationService

conversation_service = ConversationService()


class MessagesService:
    def __init__(self) -> None:
        pass

    def add_conversation_message(self, conversationId: str, text: str) -> Message:
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection = db["conversations"]

            conversation = conversation_collection.find_one(
                filter={"_id": conversationId}
            )
            messages_collection = db["messages"]

            if conversation is None:
                createConversation = conversation_service.create_conversation()
                conversationId = createConversation._id

            new_message = Message(
                conversationId=conversationId, role=MessageRole.USER.value, text=text
            )
            messages_collection.insert_one(new_message.toDict(_idCheck=False))
            return new_message
        except Exception as e:
            raise e

    def get_conversation_messages(self, conversationId: str):
        db = get_db()
        try:
            if db is None:
                raise Exception("Database connection is not available.")

            conversation_collection = db["conversations"]

            conversation = conversation_collection.find_one(
                filter={"_id": conversationId}
            )

            if conversation is None:
                raise Exception("Conversation not found")

            messages_collection = db["messages"]

            cursor = messages_collection.find(
                {"conversationId": conversationId},
                limit=30,
                skip=0,
                sort=[("createdAt", pymongo.ASCENDING)],
            )

            message_list: List[Message] = []

            for document in cursor:
                message = Message.from_document(document)
                print("Message: ", message)
                message_list.append(message)

            return message_list
        except Exception as e:
            raise e
