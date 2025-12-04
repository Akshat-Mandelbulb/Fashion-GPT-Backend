import logging
from typing import Optional

from flask import jsonify, request

from services import messages_service
from utils.exceptions import ValidationError

logger = logging.getLogger(__name__)


class MessagesController:
    @staticmethod
    def add_conversation_message(conversationId: Optional[str] = None):
        """
        Adds a message to a conversation.

        Args:
            conversationId (Optional[str]): The ID of the conversation. If None, a new conversation is created.

        Returns:
            Response: JSON response containing the added message data.
        """
        logger.info(f"Received request to add message. Conversation ID: {conversationId}")
        # Exceptions will be caught by global error handler
        requestData = request.get_json()
        if not requestData:
            raise ValidationError("Request body is missing or invalid JSON.")

        query = requestData.get("query")

        if not query:
            logger.warning("Missing 'query' field in request body.")
            raise ValidationError("Missing 'query' field in request body.")

        new_message = messages_service.add_conversation_message(
            text=requestData["query"], conversationId=conversationId
        )
        logger.info("Successfully added message to conversation.")
        return jsonify({"success": True, "data": new_message.toDict()})

    @staticmethod
    def get_conversation_messages(conversationId: str):
        """
        Retrieves messages for a specific conversation.

        Args:
            conversationId (str): The ID of the conversation.

        Returns:
            Response: JSON response containing the list of messages.
        """
        logger.info(f"Received request to get messages for conversation: {conversationId}")
        # Exceptions will be caught by global error handler
        messages = messages_service.get_conversation_messages(conversationId)
        logger.info(f"Successfully retrieved {len(messages)} messages.")
        return jsonify(
            {"success": True, "data": [message.toDict() for message in messages]}
        )
