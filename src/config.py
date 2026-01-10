import os
import urllib.parse

from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SECRET_KEY: str = os.environ.get("SECRET_KEY") or "dev-key-please-change-in-prod"

    # Azure Search Configuration
    AZURE_SEARCH_ADMIN_KEY: str = os.environ.get("AZURE_SEARCH_ADMIN_KEY") or ""
    AZURE_SEARCH_ENDPOINT: str = os.environ.get("AZURE_SEARCH_ENDPOINT") or ""
    AZURE_SEARCH_INDEX_NAME: str = os.environ.get("AZURE_SEARCH_INDEX_NAME") or ""
    AZURE_SEARCH_RECREATE_INDEX: bool = (
        os.environ.get("AZURE_SEARCH_RECREATE_INDEX", "False").lower() == "True"
    )

    # Azure Open Ai Configuration
    AZURE_OPENAI_ENDPOINT: str = os.environ.get("AZURE_OPENAI_ENDPOINT") or ""
    AZURE_OPENAI_KEY: str = os.environ.get("AZURE_OPENAI_KEY") or ""
    AZURE_OPENAI_API_VERSION: str = os.environ.get("AZURE_OPENAI_API_VERSION") or ""
    AZURE_OPENAI_DEPLOYMENT_NAME: str = (
        os.environ.get("AZURE_OPENAI_DEPLOYMENT_NAME") or ""
    )

    # Azure Storage Configuration
    AZURE_STORAGE_CONNECTION_STRING: str = (
        os.environ.get("AZURE_STORAGE_CONNECTION_STRING") or ""
    )
    AZURE_STORAGE_ACCOUNT_NAME: str = os.environ.get("AZURE_STORAGE_ACCOUNT_NAME") or ""
    AZURE_STORAGE_ACCOUNT_KEY: str = os.environ.get("AZURE_STORAGE_ACCOUNT_KEY") or ""

    # Azure Function App Configuration
    AZURE_FUNCTION_URL: str = os.environ.get("AZURE_FUNCTION_URL") or ""

    # Azure Communication Configuration
    AZURE_COMMUNICATION_ENDPOINT: str = (
        os.environ.get("AZURE_COMMUNICATION_ENDPOINT") or ""
    )
    AZURE_COMMUNICATION_KEY: str = os.environ.get("AZURE_COMMUNICATION_KEY") or ""
    AZURE_COMMUNICATION_CONNECTION_STRING: str = (
        os.environ.get("AZURE_COMMUNICATION_CONNECTION_STRING") or ""
    )

    # Azure Email Service Configuration
    AZURE_EMAIL_SENDER_ADDRESS: str = os.environ.get("AZURE_EMAIL_SENDER_ADDRESS") or ""

    MAX_CONTENT_LENGTH: int = 100 * 1024 * 1024
    RESPONSE_TIMEOUT: int = 300

    # MongoDB Configuration
    USE_LOCAL_MONGO: bool = os.environ.get("MONGO_LOCAL", "True").lower() == "true"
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

    # JWT
    JWT_SECRET_KEY: str = os.environ.get("JWT_SECRET_KEY") or ""
    JWT_ALGORITHM: str = os.environ.get("JWT_ALGORITHM") or ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", default="120")
    )
    REFRESH_TOKEN_EXPIRE_MINUTES: int = int(
        os.environ.get("REFRESH_TOKEN_EXPIRE_MINUTES", default="43200")
    )

    # Application
    FRONTEND_BASE_URL: str = (
        os.environ.get("FRONTEND_BASE_URL") or "http://localhost:5173"
    )
    EMAIL_RESEND_COOLDOWN_SECONDS: int = int(
        os.environ.get("EMAIL_RESEND_COOLDOWN_SECONDS", default="120")
    )
    PORT: int = 8000
    ENVIRONMENT: str = os.environ.get("ENVIRONMENT") or "production"
