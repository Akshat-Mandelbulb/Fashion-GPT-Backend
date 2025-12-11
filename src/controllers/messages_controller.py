import logging
from typing import Optional

from quart import jsonify, request

from models.message_model import MessageRole
from services.messages_service.add_conversation_message import \
    add_conversation_message
from services.messages_service.get_conversation_messages import \
    get_conversation_messages
from utils.exceptions import ValidationError
from utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)


class MessagesController:
    @staticmethod
    async def add_conversation_message(conversationId: Optional[str] = None):
        """
        Adds a message to a conversation.

        Args:
            conversationId (Optional[str]): The ID of the conversation. If None, a new conversation is created.

        Returns:
            Response: JSON response containing the added message data.
        """
        logger.info(f"Received request to add message. Conversation ID: {conversationId}")
        # Exceptions will be caught by global error handler
        form = await request.form
        files = await request.files
        uploaded_files = files.getlist("files")
        if not form:
            raise ValidationError("Request body is missing or invalid JSON.")

        query = form.get("query")

        if not query:
            logger.warning("Missing 'query' field in request body.")
            raise ValidationError("Missing 'query' field in request body.")

        user_message, assistant_message, new_conversation = await add_conversation_message(
            text=query, conversation_id=conversationId, files=uploaded_files
        )
        logger.info("Successfully added message to conversation.")
        return jsonify({
            "success": True,
            "data": to_camel_case_dict({
                MessageRole.USER.value: user_message.model_to_dict(),
                MessageRole.ASSISTANT.value: assistant_message.model_to_dict(),
                "newConversation": new_conversation.model_to_dict() if new_conversation else None
            })
        })

    @staticmethod
    async def get_conversation_messages(conversationId: str):
        """
        Retrieves messages for a specific conversation.

        Args:
            conversationId (str): The ID of the conversation.

        Returns:
            Response: JSON response containing the list of messages.
        """
        logger.info(f"Received request to get messages for conversation: {conversationId}")

        messages = await get_conversation_messages(conversationId)
        logger.info(f"Successfully retrieved {len(messages)} messages.")

        return jsonify(
            {"success": True, "data": [to_camel_case_dict(message.model_to_dict()) for message in messages]}
        )
