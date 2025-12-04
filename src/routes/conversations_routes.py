from flask import Blueprint

from controllers.conversations_controller import ConversationsController
from controllers.messages_controller import MessagesController

conversation_bp = Blueprint("conversations", __name__, url_prefix="/conversations")


@conversation_bp.get("")
def get_conversations():
    """
    Route to get a list of conversations.
    """
    return ConversationsController.get_conversations()


@conversation_bp.post("")
def create_conversation():
    """
    Route to create a new conversation.
    """
    return ConversationsController.create_conversation()


@conversation_bp.get("/<string:id>")
def get_conversation_by_id(id):
    """
    Route to get a specific conversation by ID.
    """
    return ConversationsController.get_conversation_by_id(id)


@conversation_bp.delete("/<string:id>")
def delete_conversation(id):
    """
    Route to delete a conversation by ID.
    """
    return ConversationsController.delete_conversation(id)


@conversation_bp.get("/<string:conversationId>/messages")
def get_conversation_messages(conversationId):
    """
    Route to get messages for a specific conversation.
    """
    return MessagesController.get_conversation_messages(conversationId)


@conversation_bp.post("/chat")
def add_conversation_message_chat():
    """
    Route to add a message to a new conversation (chat).
    """
    return MessagesController.add_conversation_message()


@conversation_bp.post("/<string:conversationId>/chat")
def add_conversation_message(conversationId):
    """
    Route to add a message to an existing conversation.
    """
    return MessagesController.add_conversation_message(conversationId)
