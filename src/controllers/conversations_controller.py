from flask import jsonify, request

from services.conversation_service import ConversationService

conversation_service: ConversationService = ConversationService()


class ConversationsController:
    @staticmethod
    def get_conversations():
        limit = request.args.get("limit", default=20, type=int)
        offset = request.args.get("offset", default=0, type=int)

        # --- Validation ---
        # 1. Check for negative values
        if limit < 1 or offset < 0:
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
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def get_conversation_by_id(id: str):
        try:
            conversation = conversation_service.get_conversation_by_id(id)
            return jsonify({"success": True, "data": conversation.toDict()}), 200
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def create_conversation():
        try:
            requestData = request.get_json()
            new_conversation = conversation_service.create_conversation(
                title=requestData.get("title"), designerId=requestData.get("designerId")
            )
            return jsonify({"success": True, "data": new_conversation.toDict()}), 201
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def delete_conversation(id: str):
        try:
            conversation_service.delete_conversation(id)
            return (
                jsonify({"success": True, "data": "Conversation deleted successfully"}),
                204,
            )
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400
