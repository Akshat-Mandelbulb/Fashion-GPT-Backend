from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
from pathlib import Path

# Get the directory where this config.py file is located
BASE_DIR = Path(__file__).parent
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):

    # Azure OpenAI
    AZURE_OPENAI_ENDPOINT: Optional[str] = "https://mansiopenai.openai.azure.com/"
    AZURE_OPENAI_KEY: Optional[str] = None  # Set in .env
    AZURE_OPENAI_API_VERSION: str = "2024-02-15-preview"
    AZURE_OPENAI_DEPLOYMENT_NAME: Optional[str] = "gpt-4o"

    # Azure Storage
    AZURE_STORAGE_CONNECTION_STRING: Optional[str] = None
    AZURE_STORAGE_ACCOUNT_NAME: Optional[str] = "tenttata"
    AZURE_STORAGE_ACCOUNT_KEY: Optional[str] = None

    # Azure Search
    AZURE_SEARCH_ENDPOINT: Optional[str] = "https://fashionbot.search.windows.net"
    AZURE_SEARCH_ADMIN_KEY: Optional[str] = None
    AZURE_SEARCH_INDEX_NAME: str = "fashion-items"
    AZURE_SEARCH_RECREATE_INDEX: bool = False

    # Database
    # Default to SQLite if not provided, for easy local dev
    DATABASE_URL: str = "sqlite:///./fashion_gpt.db" 
    MONGO_URI: Optional[str] = None
    MONGO_DB_NAME: Optional[str] = "fashnova_db"

    # Auth / JWT
    JWT_SECRET: Optional[str] = "dev-secret-please-change"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    # Application
    ENVIRONMENT: str = "development"
    PORT: int = 5000

    # Pydantic Settings Config
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",  # ignore any other env vars not defined above
    )


settings = Settings()