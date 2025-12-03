import os
import urllib.parse

from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SECRET_KEY: str = os.environ.get("SECRET_KEY") or "dev-key-please-change-in-prod"

    # MongoDB Configuration
    USE_LOCAL_MONGO: bool = os.environ.get("MONGO_LOCAL", "true").lower() == "true"
    MONGO_USER: str = os.environ.get("MONGO_USER") or ""
    MONGO_PASSWORD: str = os.environ.get("MONGO_PASSWORD") or ""
    MONGO_HOST: str = os.environ.get("MONGO_HOST") or ""
    MONGO_DB_NAME: str = os.environ.get("MONGO_DB_NAME") or ""

    if not USE_LOCAL_MONGO and MONGO_USER and MONGO_PASSWORD and MONGO_HOST:
        escaped_user = urllib.parse.quote_plus(MONGO_USER)
        escaped_pass = urllib.parse.quote_plus(MONGO_PASSWORD)

        # Construct the final, safe connection URI
        MONGO_URI = f"mongodb+srv://{escaped_user}:{escaped_pass}@{MONGO_HOST}/"
    else:
        # Fallback for local development or simple connection
        MONGO_URI = "mongodb://localhost:27017/fashion_gpt"
        print("Using local MongoDB configuration.")

    # Application
    BASE_URL: str = os.environ.get("BASE_URL") or "http://localhost:8000"
    PORT: int = 8000
