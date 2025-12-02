from typing import Optional

from pymongo import MongoClient
from pymongo.database import Database

from config import Config

client: Optional[MongoClient] = None
db: Optional[Database] = None


def init_db() -> Database | None:
    """Initializes the MongoDB connection and sets the global db object."""
    global client
    global db

    if client is None:
        try:
            # Connect to MongoDB using the URI
            client = MongoClient(Config.MONGO_URI)
            # Assign the specific database
            db = client.get_database()
            print("MongoDB connection successful.")
        except Exception as e:
            print(f"Error connecting to MongoDB: {e}")
            client = None
            db = None
    return db


def close_db(e=None):
    """Closes the MongoDB connection."""
    global client
    global db

    # Close the client if it's open
    # if isinstance(client, MongoClient):
    #     try:
    #         # 2. Call the client's close method
    #         client.close()
    #     except Exception:
    #         # Ignore exceptions during close, as the main goal is to free the socket.
    #         pass

    # Clear both client and db references
    client = None
    db = None
    print("MongoDB connection closed.")


def get_db() -> Optional[Database]:
    """Returns the current MongoDB database object."""
    # Ensure the connection is initialized if it hasn't been already
    if db is None:
        return init_db()
    return db
