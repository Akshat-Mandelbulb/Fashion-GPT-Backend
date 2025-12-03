from flask import Blueprint, Flask

from config import Config
from database import close_db, init_db
from routes.conversations_routes import conversation_bp


def create_app() -> Flask:
    app = Flask(__name__)

    # Initialize the DB connection when the app starts
    init_db()

    app.teardown_appcontext(close_db)

    # Load config from config.py
    app.config.from_object(Config)

    api_v1 = Blueprint("api", __name__, url_prefix="/api")

    api_v1.register_blueprint(conversation_bp)

    app.register_blueprint(api_v1)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=Config.PORT, debug=True)
