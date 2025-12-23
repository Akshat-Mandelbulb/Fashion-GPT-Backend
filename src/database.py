import asyncio
import logging
from typing import Optional

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from config import Config
from utils.exceptions import DatabaseConnectionError

logger = logging.getLogger(__name__)

client: Optional[AsyncIOMotorClient] = None
db: Optional[AsyncIOMotorDatabase] = None


def init_db() -> AsyncIOMotorDatabase:
    """
    Initializes the MongoDB connection and sets the global db object.

    Returns:
        Database | None: The MongoDB database object if successful, None otherwise.
    """
    global client
    global db

    if client is None:
        try:
            # Connect to MongoDB using the URI
            client = AsyncIOMotorClient(Config.MONGO_URI)
            # Assign the specific database
            db = client.get_database(Config.MONGO_DB_NAME)
            logger.info("MongoDB connection successful.")
        except Exception as e:
            logger.error(f"Error connecting to MongoDB: {e}", exc_info=True)
            client = None
            db = None
            raise DatabaseConnectionError(f"Failed to connect to MongoDB: {e}")
    if db is None:
        raise DatabaseConnectionError("Failed to connect to MongoDB")
    return db


def close_db(e=None):
    """
    Closes the MongoDB connection.

    Args:
        e (Exception, optional): An exception that occurred, if any.
    """
    global client
    global db

    # Close the client if it's open
    if isinstance(client, AsyncIOMotorClient):
        try:
            # 2. Call the client's close method
            client.close()
        except Exception:
            # Ignore exceptions during close, as the main goal is to free the socket.
            pass

    # Clear both client and db references
    client = None
    db = None
    logger.info("MongoDB connection closed.")


def get_db() -> AsyncIOMotorDatabase:
    """
    Returns the current MongoDB database object.
    Checks if the connected client belongs to the current running loop.
    """
    global client, db

    # 1. Get the current loop running this specific request
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    # 2. Check if we have a client, and if it's attached to the WRONG loop
    if client is not None:
        if client.io_loop != current_loop:
            logger.warning(
                "⚠️ Loop mismatch detected (Main Loop vs Request Loop). Reconnecting..."
            )
            client.close()
            client = None
            db = None

    # 3. Re-initialize if necessary
    if db is None:
        return init_db()

    return db
