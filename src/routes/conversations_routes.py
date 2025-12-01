from flask import Blueprint

conversation_bp = Blueprint("conversations", __name__, url_prefix="/conversations")


@conversation_bp.get("/")
def get_conversations():
    return []
