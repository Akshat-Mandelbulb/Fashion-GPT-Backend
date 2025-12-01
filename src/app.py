from flask import Blueprint, Flask

from config import Config
from database import configure_database
from routes.conversations_routes import conversation_bp


def create_app() -> Flask:
    app = Flask(__name__)

    # Load config from config.py
    app.config.from_object(Config)
    configure_database(app)

    api_v1 = Blueprint("api", __name__, url_prefix="/api")

    api_v1.register_blueprint(conversation_bp)

    app.register_blueprint(api_v1)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=Config.PORT, debug=True)
