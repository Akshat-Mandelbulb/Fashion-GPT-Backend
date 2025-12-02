from flask import jsonify, request

from models.conversations_model import ConversationCreate
from services.conversation_service import ConversationService

conversation_service = ConversationService()


class ConversationsController:
    @staticmethod
    def get_conversation():
        try:
            conversations = conversation_service.get_conversations()
            return jsonify({"success": True, "data": conversations}), 200
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400

    @staticmethod
    def create_conversation():
        try:
            requestData = request.get_json()
            requestModel = ConversationCreate(**requestData)
            new_conversation = conversation_service.create_conversation(requestModel)
            return jsonify({"success": True, "data": new_conversation}), 201
        except Exception as e:
            return jsonify({"success": False, "message": str(e)}), 400
