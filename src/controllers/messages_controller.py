from flask import jsonify, request

from services.messages_service import MessagesService

messages_service = MessagesService()


class MessagesController:
    @staticmethod
    def add_conversation_message(conversationId: str):
        try:
            requestData = request.get_json()
            new_message = messages_service.add_conversation_message(
                conversationId=conversationId, text=requestData["text"]
            )
            return jsonify({"success": True, "data": new_message.toDict()})
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def get_conversation_messages(conversationId: str):
        try:
            messages = messages_service.get_conversation_messages(conversationId)
            return jsonify(
                {"success": True, "data": [message.toDict() for message in messages]}
            )
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400
