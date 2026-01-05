import logging

from quart import jsonify, request

from modules.collections.models.collections_model import CreateCollectionRequest
from modules.collections.services import collections_service
from shared.utils.constants import ErrorMessages
from shared.utils.decorators import time_execution
from shared.utils.exceptions import InvalidRequestError, ValidationError
from shared.utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)


class CollectionsController:
    @staticmethod
    @time_execution
    async def create_collection():
        logger.info("Received request to get collections.")

        form = await request.form
        files = await request.files

        if not form:
            raise InvalidRequestError()

        validated_data = CreateCollectionRequest(**form.to_dict())

        new_collection = await collections_service.create_collection(
            collection_name=validated_data.name,
            user_id=validated_data.userId,
            collection_description=validated_data.description,
            cover_image=files.get("coverImage"),
        )

        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(new_collection.model_dump(mode="json")),
                }
            ),
            201,
        )

    @staticmethod
    @time_execution
    async def get_collections():
        limit = request.args.get("limit", default=20, type=int)
        offset = request.args.get("offset", default=0, type=int)

        # --- Validation ---
        # 1. Check for negative values
        if limit < 1 or offset < 0:
            logger.warning(
                f"Invalid pagination parameters: limit={limit}, offset={offset}"
            )
            raise ValidationError()

        # 2. Enforce a maximum limit (Security/Performance)
        MAX_LIMIT = 50
        if limit > MAX_LIMIT:
            logger.warning(f"Requested limit {limit} exceeds maximum {MAX_LIMIT}")
            raise ValidationError(
                ErrorMessages.LIMIT_EXCEEDED.format(limit=limit, max_limit=MAX_LIMIT)
            )

        collections, total = await collections_service.get_collections(limit, offset)
        logger.info(f"Successfully retrieved {len(collections)} collections.")

        response_data = {
            "total": total,
            "size": len(collections),
            "limit": limit,
            "offset": offset,
            "results": [collection.model_dump() for collection in collections],
        }

        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(response_data),
                }
            ),
            200,
        )

    @staticmethod
    @time_execution
    async def get_collection_by_id(collection_id: str):
        """
        Retrieves a specific collection by its ID.

        Args:
            collection_id (str): The ID of the collection to retrieve.

        Returns:
            Response: JSON response containing the collection data.
        """
        logger.info(f"Received request to get collection by ID: {collection_id}")
        # Exceptions will be caught by global error handler
        collection = await collections_service.get_collection_by_id(collection_id)
        logger.info(f"Successfully retrieved collection: {collection_id}")
        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(collection.model_dump()),
                }
            ),
            200,
        )

    @staticmethod
    @time_execution
    async def delete_collection(collection_id: str):
        """
        Deletes a collection by its ID.

        Args:
            collection_id (str): The ID of the collection to delete.

        Returns:
            Response: JSON response indicating success or failure.
        """
        logger.info(f"Received request to delete collection: {collection_id}")
        # Exceptions will be caught by global error handler
        await collections_service.delete_collection(collection_id)
        logger.info(f"Successfully deleted collection: {collection_id}")
        return (
            "",
            204,
        )

    @staticmethod
    @time_execution
    async def get_collection_images(collection_id: str):
        limit = request.args.get("limit", default=20, type=int)
        offset = request.args.get("offset", default=0, type=int)

        # --- Validation ---
        # 1. Check for negative values
        if limit < 1 or offset < 0:
            logger.warning(
                f"Invalid pagination parameters: limit={limit}, offset={offset}"
            )
            raise ValidationError()

        # 2. Enforce a maximum limit (Security/Performance)
        MAX_LIMIT = 50
        if limit > MAX_LIMIT:
            logger.warning(f"Requested limit {limit} exceeds maximum {MAX_LIMIT}")
            raise ValidationError(
                ErrorMessages.LIMIT_EXCEEDED.format(limit=limit, max_limit=MAX_LIMIT)
            )

        images, total = await collections_service.get_collection_images(
            collection_id, limit, offset
        )
        logger.info(f"Successfully retrieved {len(images)} collections.")

        response_data = {
            "total": total,
            "size": len(images),
            "limit": limit,
            "offset": offset,
            "results": [image.model_to_dict(["hash"]) for image in images],
        }

        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(response_data),
                }
            ),
            200,
        )

    @staticmethod
    @time_execution
    async def add_image_to_collection(collection_id: str, image_id: str):
        await collections_service.add_image_to_collection(collection_id, image_id)
        return (
            "",
            204,
        )

    @staticmethod
    @time_execution
    async def remove_image_from_collection(collection_id: str, image_id: str):
        await collections_service.remove_image_from_collection(collection_id, image_id)
        return (
            "",
            204,
        )

    @staticmethod
    @time_execution
    async def manage_image_in_collections():
        data = await request.get_json()

        if not data:
            raise InvalidRequestError()

        from modules.collections.models.collections_model import (
            ManageCollectionImageRequest,
        )

        validated_data = ManageCollectionImageRequest(**data)

        await collections_service.manage_image_in_collections(
            image_id=validated_data.imageId,
            collection_ids_to_add=validated_data.collectionIdsToAdd,
            collection_ids_to_remove=validated_data.collectionIdsToRemove,
        )

        return (
            jsonify(
                {
                    "success": True,
                    "message": "Image collections updated successfully",
                }
            ),
            200,
        )

    @staticmethod
    @time_execution
    async def get_image_collection_ids(image_id: str):
        collection_ids = await collections_service.get_image_collection_ids(image_id)
        return (
            jsonify(
                {
                    "success": True,
                    "data": collection_ids,
                }
            ),
            200,
        )
