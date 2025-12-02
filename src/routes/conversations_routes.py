from flask import Blueprint, jsonify, request

from controllers.conversations_controller import ConversationsController

conversation_bp = Blueprint("conversations", __name__, url_prefix="/conversations")


conversation_bp.get("")(ConversationsController.get_conversations)

conversation_bp.get("/<string:id>")(ConversationsController.get_conversation_by_id)

conversation_bp.post("")(ConversationsController.create_conversation)

conversation_bp.delete("/<string:id>")(ConversationsController.delete_conversation)
