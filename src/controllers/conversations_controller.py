import logging

from flask import jsonify, request

from services import conversation_service

logger = logging.getLogger(__name__)


class ConversationsController:
    @staticmethod
    def get_conversations():
        """
        Retrieves a list of conversations with pagination.

        Returns:
            Response: JSON response containing the list of conversations and metadata.
        """
        logger.info("Received request to get conversations.")
        limit = request.args.get("limit", default=20, type=int)
        offset = request.args.get("offset", default=0, type=int)

        # --- Validation ---
        # 1. Check for negative values
        if limit < 1 or offset < 0:
            logger.warning(f"Invalid pagination parameters: limit={limit}, offset={offset}")
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "Limit and offset parameters must be valid integers.",
                    }
                ),
                400,
            )

        # 2. Enforce a maximum limit (Security/Performance)
        MAX_LIMIT = 50
        if limit > MAX_LIMIT:
            logger.warning(f"Requested limit {limit} exceeds maximum {MAX_LIMIT}")
            return (
                jsonify(
                    {
                        "success": False,
                        "message": f"Requested limit ({limit}) exceeds the maximum allowed limit of {MAX_LIMIT}.",
                    }
                ),
                400,
            )

        # --- Execution ---

        try:
            conversations, total = conversation_service.get_conversations(limit, offset)
            logger.info(f"Successfully retrieved {len(conversations)} conversations.")
            return (
                jsonify(
                    {
                        "success": True,
                        "data": {
                            "total": total,
                            "size": len(conversations),
                            "limit": limit,
                            "offset": offset,
                            "results": [
                                conversation.toDict() for conversation in conversations
                            ],
                        },
                    }
                ),
                200,
            )
        except Exception as e:
            logger.error(f"Error retrieving conversations: {str(e)}", exc_info=True)
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def get_conversation_by_id(id: str):
        """
        Retrieves a specific conversation by its ID.

        Args:
            id (str): The ID of the conversation to retrieve.

        Returns:
            Response: JSON response containing the conversation data.
        """
        logger.info(f"Received request to get conversation by ID: {id}")
        try:
            conversation = conversation_service.get_conversation_by_id(id)
            logger.info(f"Successfully retrieved conversation: {id}")
            return jsonify({"success": True, "data": conversation.toDict()}), 200
        except Exception as e:
            logger.error(f"Error retrieving conversation {id}: {str(e)}", exc_info=True)
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def create_conversation():
        """
        Creates a new conversation.

        Returns:
            Response: JSON response containing the created conversation data.
        """
        logger.info("Received request to create a new conversation.")
        try:
            requestData = request.get_json()
            new_conversation = conversation_service.create_conversation(
                title=requestData.get("title"), designerId=requestData.get("designerId")
            )
            logger.info(f"Successfully created conversation: {new_conversation._id}")
            return jsonify({"success": True, "data": new_conversation.toDict()}), 201
        except Exception as e:
            logger.error(f"Error creating conversation: {str(e)}", exc_info=True)
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def delete_conversation(id: str):
        """
        Deletes a conversation by its ID.

        Args:
            id (str): The ID of the conversation to delete.

        Returns:
            Response: JSON response indicating success or failure.
        """
        logger.info(f"Received request to delete conversation: {id}")
        try:
            conversation_service.delete_conversation(id)
            logger.info(f"Successfully deleted conversation: {id}")
            return (
                jsonify({"success": True, "data": "Conversation deleted successfully"}),
                204,
            )
        except Exception as e:
            logger.error(f"Error deleting conversation {id}: {str(e)}", exc_info=True)
            return jsonify({"success": False, "message": str(e)}), 400
