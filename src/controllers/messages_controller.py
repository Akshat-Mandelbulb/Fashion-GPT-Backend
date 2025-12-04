from typing import Optional

from flask import jsonify, request

from services import messages_service


class MessagesController:
    @staticmethod
    def add_conversation_message(conversationId: Optional[str] = None):
        try:
            requestData = request.get_json()
            query = requestData.get("query")

            if not query:
                raise ValueError("Missing 'query' field in request body.")

            new_message = messages_service.add_conversation_message(
                text=requestData["query"], conversationId=conversationId
            )
            return jsonify({"success": True, "data": new_message.toDict()})
        except ValueError as ve:
            return jsonify({"success": False, "message": str(ve)}), 400
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 500

    @staticmethod
    def get_conversation_messages(conversationId: str):
        try:
            messages = messages_service.get_conversation_messages(conversationId)
            return jsonify(
                {"success": True, "data": [message.toDict() for message in messages]}
            )
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 500
