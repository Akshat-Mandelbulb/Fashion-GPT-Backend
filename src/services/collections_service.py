import logging
from typing import Optional

from database import get_db
from models.collections_model import Collection

logger = logging.getLogger(__name__)


async def create_collection(collection_name: str, user_id: str, collection_description: Optional[str]) -> Collection:
    db = get_db()

    collection_collection = db.get_collection("collections")

    new_collection = Collection(name=collection_name, description=collection_description, user_id=user_id)

    await collection_collection.insert_one(new_collection.model_to_dict())
    logger.info(f"Created new collection: {new_collection.get_id()}")

    return new_collection
