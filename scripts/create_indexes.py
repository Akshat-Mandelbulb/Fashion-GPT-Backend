import asyncio
import os
import sys

# Add src directory to path so we can import database module
sys.path.append(os.path.join(os.path.dirname(__file__), "../src"))

import pymongo

from database import get_db


async def create_indexes():
    print("Connecting to database...")
    db = get_db()

    print("Creating indexes for 'conversations' collection...")
    conversations = db.get_collection("conversations")
    # Index for sorting by updated_at (descending)
    await conversations.create_index([("updated_at", pymongo.DESCENDING)])
    # Index for filtering by designer_id (already in model meta, but good to ensure)
    await conversations.create_index([("designer_id", pymongo.ASCENDING)])
    print("Indexes created for 'conversations'.")

    print("Creating indexes for 'messages' collection...")
    messages = db.get_collection("messages")
    # Index for filtering by conversation_id
    await messages.create_index([("conversation_id", pymongo.ASCENDING)])
    print("Indexes created for 'messages'.")

    print("Creating indexes for 'conversation_images' collection...")
    images = db.get_collection("conversation_images")
    # Compound index for conversation_id and image_id
    await images.create_index(
        [("conversation_id", pymongo.ASCENDING), ("image_id", pymongo.ASCENDING)]
    )
    print("Indexes created for 'conversation_images'.")

    print("Creating indexes for 'collections' collection...")
    collections = db.get_collection("collections")
    await collections.create_index([("collection_id", pymongo.ASCENDING)], unique=True)
    await collections.create_index([("user_id", pymongo.ASCENDING)])
    print("Indexes created for 'collections'.")

    print("Creating indexes for 'images' collection...")
    images_coll = db.get_collection("images")
    await images_coll.create_index([("collection_ids", pymongo.ASCENDING)])
    print("Indexes created for 'images'.")

    print("All indexes created successfully.")


if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(create_indexes())
