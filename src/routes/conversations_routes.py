from flask import Blueprint

from controllers.conversations_controller import ConversationsController
from controllers.messages_controller import MessagesController

conversation_bp = Blueprint("conversations", __name__, url_prefix="/conversations")


conversation_bp.get("")(ConversationsController.get_conversations)

conversation_bp.post("")(ConversationsController.create_conversation)

conversation_bp.get("/<string:id>")(ConversationsController.get_conversation_by_id)

conversation_bp.delete("/<string:id>")(ConversationsController.delete_conversation)


conversation_bp.get("/<string:conversationId>/messages")(
    MessagesController.get_conversation_messages
)
conversation_bp.post("/chat")(MessagesController.add_conversation_message)

conversation_bp.post("/<string:conversationId>/chat")(
    MessagesController.add_conversation_message
)
