from database import get_db
from models.conversations_model import Conversation
from models.message_model import Message, MessageRole
from services.conversation_service import ConversationService

conversation_service = ConversationService()


class MessagesService:
    def __init__(self) -> None:
        pass

    def add_chat_message(self, conversationId: str, text: str):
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
                createConversation: Conversation = Conversation.from_document(
                    conversation_service.create_conversation()
                )
                conversationId = createConversation._id

            new_message = Message(
                conversationId=conversationId, role=MessageRole.USER.value, text=text
            )
            messages_collection.insert_one(new_message.toDict(_idCheck=False))
            updatedResult = {**new_message.toDict()}
            return updatedResult
        except Exception as e:
            raise e
