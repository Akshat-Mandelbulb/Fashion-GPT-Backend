import logging

from quart import Blueprint

from controllers.conversations_controller import ConversationsController
from controllers.images_controller import ImagesController
from controllers.messages_controller import MessagesController

logger = logging.getLogger(__name__)

conversation_bp = Blueprint("conversations", __name__, url_prefix="/conversations")


@conversation_bp.get("")
async def get_conversations():
    """
    Route to get all conversations.

    Returns:
        List of conversations.
    """
    logger.info("📡 Endpoint hit: GET /conversations")
    return await ConversationsController.get_conversations()


@conversation_bp.post("")
async def create_conversation():
    """
    Route to create a new conversation.

    Returns:
        The created conversation.
    """
    logger.info("📡 Endpoint hit: POST /conversations")
    return await ConversationsController.create_conversation()


@conversation_bp.get("/<string:conversation_id>")
async def get_conversation_by_id(conversation_id: str):
    """
    Route to get a specific conversation by ID.

    Args:
        conversation_id: The ID of the conversation to retrieve.

    Returns:
        The conversation with the specified ID.
    """
    logger.info(f"📡 Endpoint hit: GET /conversations/{conversation_id}")
    return await ConversationsController.get_conversation_by_id(conversation_id)


@conversation_bp.delete("/<string:conversation_id>")
async def delete_conversation(conversation_id: str):
    """
    Route to delete a conversation by ID.

    Args:
        conversation_id: The ID of the conversation to delete.

    Returns:
        The deleted conversation.
    """
    logger.info(f"📡 Endpoint hit: DELETE /conversations/{conversation_id}")
    return await ConversationsController.delete_conversation(conversation_id)


@conversation_bp.get("/<string:conversation_id>/messages")
async def get_conversation_messages(conversation_id: str):
    """
    Route to get messages for a specific conversation.

    Args:
        conversation_id: The ID of the conversation to retrieve messages for.

    Returns:
        List of messages for the specified conversation.
    """
    logger.info(f"📡 Endpoint hit: GET /conversations/{conversation_id}/messages")
    return await MessagesController.get_conversation_messages(conversation_id)


@conversation_bp.post("/chat")
async def add_conversation_message_chat():
    """
    Route to add a message to a new conversation (chat).

    Expects a JSON request with:
    - query: The content of the message.

    Returns:
        The added message.
    """
    logger.info("📡 Endpoint hit: POST /conversations/chat")
    return await MessagesController.add_conversation_message()


@conversation_bp.post("/<string:conversation_id>/chat")
async def add_conversation_message(conversation_id: str):
    """
    Route to add a message to an existing conversation.

    Args:
        conversation_id: The ID of the conversation to add the message to.

    Expects a JSON request with:
    - query: The content of the message.

    Returns:
        The added message.
    """
    logger.info(f"📡 Endpoint hit: POST /conversations/{conversation_id}/chat")
    return await MessagesController.add_conversation_message(conversation_id)


@conversation_bp.post("/<string:conversation_id>/images")
async def upload_conversation_images(conversation_id: str):
    """
    Route to upload images to a conversation.

    Args:
        conversation_id: The ID of the conversation to upload images to.

    Returns:
        The uploaded images.
    """
    logger.info(f"📡 Endpoint hit: POST /conversations/{conversation_id}/images")
    return await ImagesController.upload_conversation_images(conversation_id)
