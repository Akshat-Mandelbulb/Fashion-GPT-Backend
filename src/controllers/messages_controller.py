from flask import jsonify, request

from services.messages_service import MessagesService

messages_service = MessagesService()


class MessagesController:
    @staticmethod
    def add_chat_message(conversationId: str):
        try:
            requestData = request.get_json()
            new_message = messages_service.add_chat_message(
                conversationId=conversationId, text=requestData["text"]
            )
            return jsonify({"success": True, "data": new_message.toDict()})
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400
