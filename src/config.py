import os
import urllib.parse

from dotenv import load_dotenv

load_dotenv()


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SECRET_KEY: str = os.environ.get("SECRET_KEY") or "dev-key-please-change-in-prod"

    # SQLAlchemy
    DATABASE_URL: str = os.environ.get(
        "DB_CONNECTION_STRING"
    ) or "sqlite:///" + os.path.join(os.getcwd(), "app.db")

    # Application
    PORT: int = 8000

    @staticmethod
    def get_db_uri():
        db_type = os.getenv("DB_TYPE", "sqlite")  # Default to sqlite

        if db_type == "azure":
            server = os.getenv("AZURE_DB_SERVER")
            database = os.getenv("AZURE_DB_NAME")
            username = os.getenv("AZURE_DB_USER_NAME")
            password = os.getenv("AZURE_DB_PASS")
            driver = "{ODBC Driver 18 for SQL Server}"

            # Check if all Azure vars exist
            if not all([server, database, username, password]):
                raise ValueError(
                    "DB_TYPE is azure, but credentials are missing in .env"
                )

            params = urllib.parse.quote_plus(
                f"DRIVER={driver};SERVER={server};DATABASE={database};"
                f"UID={username};PWD={password};Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
            )
            return f"mssql+pyodbc:///?odbc_connect={params}"

        else:
            # Default to Local SQLite
            # This creates a file named 'dev.db' in your project folder
            basedir = os.path.abspath(os.path.dirname(__file__))
            return "sqlite:///" + os.path.join(basedir, "..", "app.db")
