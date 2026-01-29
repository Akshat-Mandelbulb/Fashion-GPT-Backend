import logging

from quart import jsonify, request

from modules.chat.services import conversation_service
from shared.utils.constants import ErrorMessages
from shared.utils.decorators import time_execution
from shared.utils.exceptions import ValidationError
from shared.utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)


class ConversationsController:
    @staticmethod
    @time_execution
    async def get_conversations():
        """
        Retrieves a list of conversations with pagination.

        Returns:
            Response: JSON response containing the list of conversations and metadata.
        """
        # Capture all request attributes automatically
        request_details = {
            attr: str(getattr(request, attr))
            for attr in dir(request)
            if not attr.startswith("_") and not callable(getattr(request, attr))
        }

        logger.info(
            f"😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️😶‍🌫️Received request to get conversations: {request_details}"
        )
        limit = request.args.get("limit", default=20, type=int)
        offset = request.args.get("offset", default=0, type=int)

        # --- Validation ---
        # 1. Check for negative values
        if limit < 1 or offset < 0:
            logger.warning(
                f"Invalid pagination parameters: limit={limit}, offset={offset}"
            )
            raise ValidationError()

        # 2. Enforce a maximum limit (Security/Performance)
        MAX_LIMIT = 50
        if limit > MAX_LIMIT:
            logger.warning(f"Requested limit {limit} exceeds maximum {MAX_LIMIT}")
            raise ValidationError(
                ErrorMessages.LIMIT_EXCEEDED.format(limit=limit, max_limit=MAX_LIMIT)
            )

        # --- Execution ---
        # Exceptions will be caught by global error handler
        conversations, total = await conversation_service.get_conversations(
            limit, offset
        )
        logger.info(f"Successfully retrieved {len(conversations)} conversations.")

        response_data = {
            "total": total,
            "size": len(conversations),
            "limit": limit,
            "offset": offset,
            "results": [conversation.model_to_dict() for conversation in conversations],
        }

        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(response_data),
                }
            ),
            200,
        )

    @staticmethod
    @time_execution
    async def get_conversation_by_id(conversation_id: str):
        """
        Retrieves a specific conversation by its ID.

        Args:
            conversation_id (str): The ID of the conversation to retrieve.

        Returns:
            Response: JSON response containing the conversation data.
        """
        logger.info(f"Received request to get conversation by ID: {conversation_id}")
        # Exceptions will be caught by global error handler
        conversation = await conversation_service.get_conversation_by_id(
            conversation_id
        )
        logger.info(f"Successfully retrieved conversation: {conversation_id}")
        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(conversation.model_to_dict()),
                }
            ),
            200,
        )

    @staticmethod
    @time_execution
    async def create_conversation():
        """
        Creates a new conversation.

        Returns:
            Response: JSON response containing the created conversation data.
        """
        logger.info("Received request to create a new conversation.")

        requestData = await request.get_json(silent=True) or {}

        new_conversation = await conversation_service.create_conversation(
            title=requestData.get("title"), designer_id=requestData.get("designerId")
        )
        logger.info(
            f"Successfully created conversation: {new_conversation.conversation_id}"
        )
        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(new_conversation.model_to_dict()),
                }
            ),
            201,
        )

    @staticmethod
    @time_execution
    async def delete_conversation(conversation_id: str):
        """
        Deletes a conversation by its ID.

        Args:
            conversation_id (str): The ID of the conversation to delete.

        Returns:
            Response: JSON response indicating success or failure.
        """
        logger.info(f"Received request to delete conversation: {conversation_id}")
        # Exceptions will be caught by global error handler
        await conversation_service.delete_conversation(conversation_id)
        logger.info(f"Successfully deleted conversation: {conversation_id}")
        return (
            "",
            204,
        )
