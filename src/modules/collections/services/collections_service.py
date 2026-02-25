import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple, cast

from werkzeug.datastructures import FileStorage

from modules.collections.models.collections_model import Collection, CollectionResponse
from modules.images.models.image_model import FilePayload, Image
from modules.images.services.images_service import ImagesService
from shared.utils.constants import ErrorMessages
from shared.utils.datetime import datetime_to_epoch
from shared.utils.decorators import time_execution
from shared.utils.exceptions import ResourceNotFoundError
from shared.utils.mongo_utils import Mongo, MongoCollections

logger = logging.getLogger(__name__)


@time_execution
async def create_collection(
    collection_name: str,
    user_id: str,
    collection_description: Optional[str] = None,
    cover_image: Optional[FileStorage] = None,
) -> CollectionResponse:
    new_collection = Collection(
        name=collection_name,
        description=collection_description,
        user_id=user_id,
    )

    cover_image_id: Optional[str] = None
    cover_image_response: Optional[Image] = None

    if (
        cover_image
        and cover_image.content_type
        and cover_image.content_type.startswith("image/")
    ):
        file_payload = FilePayload(
            filename=cover_image.filename or "unknown",
            content=cover_image.read(),
            content_type=cover_image.content_type,
        )
        upload_response = await ImagesService.upload_and_analyse_images(
            files=[file_payload]
        )
        upload_result = upload_response.results[0]

        if upload_result.image:
            cover_image_id = upload_result.image.image_id
            cover_image_response = upload_result.image

    if cover_image_id:
        new_collection.cover_image_id = cover_image_id
        new_collection.is_custom_cover_image = True

    await Mongo.insert_one(
        collection_name=MongoCollections.COLLECTIONS,
        document=new_collection.model_to_dict(),
    )
    logger.info(f"Created new collection: {new_collection.get_id()}")

    return new_collection.to_response(cover_image_response)


@time_execution
async def get_collections(
    limit: int, offset: int
) -> Tuple[List[CollectionResponse], int]:
    num_of_documents = await Mongo.count_documents(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"is_deleted": {"$ne": True}},
    )

    if num_of_documents == 0:
        logger.info("No collections found")
        return [], 0

    if offset > num_of_documents:
        logger.warning(
            f"Offset {offset} is out of range. Total documents: {num_of_documents}"
        )
        return [], 0

    documents = (
        await Mongo.find(
            collection_name=MongoCollections.COLLECTIONS,
            filters={"is_deleted": {"$ne": True}},
            skip=offset,
            limit=limit,
            sort={"updated_at": -1},
        )
        or []
    )

    # Collect all cover_image_ids
    cover_image_ids = [
        doc.get("cover_image_id", "") for doc in documents if doc.get("cover_image_id")
    ]

    # Fetch all cover images using ImagesService to handle expiry
    images_map: Dict[str, Image] = {}
    if cover_image_ids:
        images_map = await ImagesService.get_images_map_by_ids(cover_image_ids)

    collection_response_list: List[CollectionResponse] = []
    for doc in documents:
        collection_model = Collection.from_document(doc)
        cover_image_data: Optional[Image] = None

        if (
            collection_model.cover_image_id
            and collection_model.cover_image_id in images_map
        ):
            cover_image_data = images_map[collection_model.cover_image_id]

        collection_response_list.append(
            CollectionResponse(
                collection_id=collection_model.get_id(),
                created_at=datetime_to_epoch(collection_model.created_at),
                description=collection_model.description,
                image_count=collection_model.image_count,
                is_shared=collection_model.is_shared,
                name=collection_model.name,
                updated_at=datetime_to_epoch(collection_model.updated_at),
                user_id=collection_model.user_id,
                cover_image=(
                    cover_image_data.model_to_dict() if cover_image_data else None
                ),
            )
        )

    return collection_response_list, num_of_documents


@time_execution
async def get_collection_by_id(collection_id: str) -> CollectionResponse:
    """
    Retrieves a specific collection by its ID.

    Args:
        collection_id (str): The ID of the collection.

    Returns:
        CollectionResponse: The collection response object.
    """
    document = await Mongo.find_one(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"collection_id": collection_id, "is_deleted": {"$ne": True}},
    )

    if document:
        collection_model = Collection.from_document(document)
        cover_image_data = None

        if collection_model.cover_image_id:
            image = await ImagesService.get_image_by_id(collection_model.cover_image_id)
            cover_image_data = image.model_to_dict()

        return CollectionResponse(
            **collection_model.model_to_dict(
                ignore_keys=["cover_image_id", "is_custom_cover_image", "_id"]
            ),
            cover_image=cover_image_data,
        )

    logger.warning(f"Collection not found: {collection_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=collection_id)
    )


@time_execution
async def delete_collection(collection_id: str) -> bool:
    """
    Deletes a collection by its ID.

    Args:
        collection_id (str): The ID of the collection to delete.

    Returns:
        bool: True if the collection was deleted, False otherwise.
    """
    update_result = await Mongo.update_one(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"collection_id": collection_id},
        update={"$set": {"is_deleted": True}},
    )

    if update_result.modified_count > 0:
        logger.info(f"Deleted collection: {collection_id}")
        return True

    logger.warning(f"Collection not found for deletion: {collection_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=collection_id)
    )


@time_execution
async def get_collection_images(
    collection_id: str, limit: int, offset: int
) -> Tuple[List[Image], int]:
    collection_exists = await Mongo.find_one(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"collection_id": collection_id, "is_deleted": {"$ne": True}},
        projection={"_id": 1},
    )

    if not collection_exists:
        raise ResourceNotFoundError()

    query_filter = {"collection_ids": collection_id}

    image_docs = (
        await Mongo.find(
            collection_name=MongoCollections.IMAGES,
            filters=query_filter,
            projection={"hash": 0},
            sort={"uploaded_at": -1},
            skip=offset,
            limit=limit,
        )
        or []
    )

    total_count = await Mongo.count_documents(
        collection_name=MongoCollections.IMAGES, filters=query_filter
    )

    if total_count == 0:
        logger.info("No images found in this collection")
        return [], 0

    images = [Image.from_document(doc) for doc in image_docs]

    return images, total_count


@time_execution
async def add_image_to_collection(collection_id: str, image_id: str):
    collection_doc = await Mongo.find_one(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"collection_id": collection_id, "is_deleted": {"$ne": True}},
        projection={"_id": 1, "image_count": 1, "is_custom_cover_image": 1},
    )

    if not collection_doc:
        raise ResourceNotFoundError()

    result = await Mongo.update_one(
        collection_name=MongoCollections.IMAGES,
        filters={"image_id": image_id},
        update={"$addToSet": {"collection_ids": collection_id}},
    )

    if result.modified_count > 0:
        current_image_count = collection_doc.get("image_count", 0)
        is_custom_cover_image = collection_doc.get("is_custom_cover_image", False)

        update_query: Dict[str, Any] = {"$inc": {"image_count": 1}}

        if current_image_count == 0 and not is_custom_cover_image:
            update_query["$set"] = {"cover_image_id": image_id}

        await Mongo.update_one(
            collection_name=MongoCollections.COLLECTIONS,
            filters={"collection_id": collection_id},
            update=update_query,
        )


@time_execution
async def remove_image_from_collection(collection_id: str, image_id: str):
    collection_doc = await Mongo.find_one(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"collection_id": collection_id, "is_deleted": {"$ne": True}},
        projection={"_id": 1, "image_count": 1, "is_custom_cover_image": 1},
    )

    if not collection_doc:
        raise ResourceNotFoundError()

    result = await Mongo.update_one(
        collection_name=MongoCollections.IMAGES,
        filters={"image_id": image_id},
        update={"$pull": {"collection_ids": collection_id}},
    )

    if result.modified_count > 0:
        current_image_count = collection_doc.get("image_count", 0)
        is_custom_cover_image = collection_doc.get("is_custom_cover_image", False)

        update_query: Dict[str, Any] = {"$inc": {"image_count": -1}}

        if current_image_count == 1 and not is_custom_cover_image:
            update_query["$unset"] = {"cover_image_id": ""}

        await Mongo.update_one(
            collection_name=MongoCollections.COLLECTIONS,
            filters={"collection_id": collection_id},
            update=update_query,
        )


@time_execution
async def manage_image_in_collections(
    image_id: str, collection_ids_to_add: List[str], collection_ids_to_remove: List[str]
):
    # 1. Fetch the image to verify existence and get current collections
    image = await Mongo.find_one(
        collection_name=MongoCollections.IMAGES,
        filters={"image_id": image_id},
        projection={"hash": 0},
    )
    if not image:
        raise ResourceNotFoundError(
            ErrorMessages.RESOURCE_NOT_FOUND.format(id=image_id)
        )

    current_collection_ids = set(image.get("collection_ids", []))

    # 2. Refine the lists based on current state
    # Add only if not already present
    actual_to_add = [
        cid for cid in collection_ids_to_add if cid not in current_collection_ids
    ]
    # Remove only if currently present
    actual_to_remove = [
        cid for cid in collection_ids_to_remove if cid in current_collection_ids
    ]

    # Quick exit if nothing to do
    if not actual_to_add and not actual_to_remove:
        return

    # 3. Verify existence of all collections involved and fetch their details
    all_related_collections = set(actual_to_add + actual_to_remove)
    collection_docs_map = {}

    if all_related_collections:
        fetched_docs = (
            await Mongo.find(
                collection_name=MongoCollections.COLLECTIONS,
                filters={
                    "collection_id": {"$in": list(all_related_collections)},
                    "is_deleted": {"$ne": True},
                },
                projection={
                    "_id": 1,
                    "collection_id": 1,
                    "image_count": 1,
                    "is_custom_cover_image": 1,
                },
            )
            or []
        )

        if len(fetched_docs) != len(all_related_collections):
            raise ResourceNotFoundError(
                "One or more provided collections do not exist."
            )

        collection_docs_map = {doc["collection_id"]: doc for doc in fetched_docs}

    # 4. Update the Image document (Set the new list)
    new_collection_ids = list(
        (current_collection_ids - set(actual_to_remove)) | set(actual_to_add)
    )

    await Mongo.update_one(
        collection_name=MongoCollections.IMAGES,
        filters={"image_id": image_id},
        update={"$set": {"collection_ids": new_collection_ids}},
    )

    # 5. Update Collections (Individual updates to handle cover logic)
    update_tasks = []

    # Handle added collections
    for collection_id in actual_to_add:
        doc = collection_docs_map.get(collection_id)
        if doc:
            current_image_count = doc.get("image_count", 0)
            is_custom = doc.get("is_custom_cover_image", False)

            update_query_for_add: Dict[str, Any] = {"$inc": {"image_count": 1}}

            if current_image_count == 0 and not is_custom:
                update_query_for_add["$set"] = {"cover_image_id": image_id}

            update_tasks.append(
                Mongo.update_one(
                    collection_name=MongoCollections.COLLECTIONS,
                    filters={"collection_id": collection_id},
                    update=update_query_for_add,
                )
            )

    # Handle removed collections
    for collection_id in actual_to_remove:
        doc = collection_docs_map.get(collection_id)
        if doc:
            current_image_count = doc.get("image_count", 0)
            is_custom = doc.get("is_custom_cover_image", False)

            update_query_for_remove: Dict[str, Any] = {"$inc": {"image_count": -1}}

            if current_image_count == 1 and not is_custom:
                update_query_for_remove["$unset"] = {"cover_image_id": ""}

            update_tasks.append(
                Mongo.update_one(
                    collection_name=MongoCollections.COLLECTIONS,
                    filters={"collection_id": collection_id},
                    update=update_query_for_remove,
                )
            )

    if update_tasks:
        await asyncio.gather(*update_tasks)


@time_execution
async def get_image_collection_ids(image_id: str) -> List[str]:
    """
    Retrieves the list of collection IDs that an image belongs to.

    Args:
        image_id (str): The ID of the image.

    Returns:
        List[str]: A list of collection IDs.
    """
    image = await Mongo.find_one(
        collection_name=MongoCollections.IMAGES,
        filters={"image_id": image_id},
        projection={"collection_ids": 1, "_id": 0},
    )

    if not image:
        raise ResourceNotFoundError(
            ErrorMessages.RESOURCE_NOT_FOUND.format(id=image_id)
        )

    raw_ids: List[str] = image.get("collection_ids", [])

    return raw_ids


@time_execution
async def get_collection_name(collection_id: str) -> Optional[str]:
    collection = await Mongo.find_one(
        collection_name=MongoCollections.COLLECTIONS,
        filters={"collection_id": collection_id, "is_deleted": {"$ne": True}},
        projection={"name": 1, "_id": 0},
    )

    if not collection:
        return None

    return cast(str, collection["name"])
