import logging
from typing import Optional

from quart import jsonify, request

from config import Config
from models.message_model import MessageRole
from services import messages_service
from utils.constants import ErrorMessages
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
        requestData = await request.get_json()
        if not requestData:
            raise ValidationError("Request body is missing or invalid JSON.")

        query = requestData.get("query")

        if not query:
            logger.warning("Missing 'query' field in request body.")
            raise ValidationError("Missing 'query' field in request body.")

        user_message, assistant_message = await messages_service.add_conversation_message(
            text=requestData["query"], conversation_id=conversationId
        )
        logger.info("Successfully added message to conversation.")
        return jsonify({"success": True, "data": to_camel_case_dict({MessageRole.USER.value: user_message.model_to_dict(), MessageRole.ASSISTANT.value: assistant_message.model_to_dict()})})

    @staticmethod
    async def get_conversation_messages(conversationId: str):
        """
        Retrieves messages for a specific conversation.

        Args:
            conversationId (str): The ID of the conversation.
            limit (int): The number of messages to retrieve.
            offset (int): The offset for pagination.

        Returns:
            Response: JSON response containing the list of messages.
        """
        logger.info(f"Received request to get messages for conversation: {conversationId}")
        path = request.path
        limit = request.args.get("limit", default=20, type=int)
        offset = request.args.get("offset", default=0, type=int)

        # --- Validation ---
        # 1. Check for negative values
        if limit < 1 or offset < 0:
            logger.warning(f"Invalid pagination parameters: limit={limit}, offset={offset}")
            raise ValidationError()

        # 2. Enforce a maximum limit (Security/Performance)
        MAX_LIMIT = 50
        if limit > MAX_LIMIT:
            logger.warning(f"Requested limit {limit} exceeds maximum {MAX_LIMIT}")
            raise ValidationError(
                ErrorMessages.LIMIT_EXCEEDED.format(limit=limit, max_limit=MAX_LIMIT)
            )


        messages, total = await messages_service.get_conversation_messages(conversationId, limit, offset)
        logger.info(f"Successfully retrieved {len(messages)} messages.")

        previousPage = None if offset == 0 else f"{Config.BASE_URL}{path}?limit={limit}&offset={offset - limit}"
        nextPage = None if offset + limit >= total else f"{Config.BASE_URL}{path}?limit={limit}&offset={offset + limit}"

        response_data = {
            "total": total,
            "size": len(messages),
            "limit": limit,
            "offset": offset,
            "previous": previousPage,
            "next": nextPage,
            "results": [
                message.model_to_dict() for message in messages
            ],
        }

        return jsonify(
            {"success": True, "data": to_camel_case_dict(response_data)}
        )
