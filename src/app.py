from flask import Blueprint, Flask

from config import Config
from database import configure_database


def create_app() -> Flask:
    app = Flask(__name__)

    # Load config from config.py
    app.config.from_object(Config)
    configure_database(app)

    api_v1 = Blueprint("api", __name__, url_prefix="/api")

    app.register_blueprint(api_v1)

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=Config.PORT, debug=True)
