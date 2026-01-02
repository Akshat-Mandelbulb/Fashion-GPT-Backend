import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from pymongo import UpdateOne
from werkzeug.datastructures import FileStorage

from database import get_db
from models.conversations_model import Conversation
from models.image_model import (
    AiSearchImage,
    BulkImageUploadResult,
    BulkUploadResponse,
    BulkUploadStatus,
    FilePayload,
    Image,
    ImageMetadata,
    ImageSourceType,
)
from services.azure_search_service import AzureSearchService
from services.azure_storage_service import AzureStorageService
from services.azure_vision_service import AzureVisionService
from utils.constants import ErrorMessages
from utils.datetime import is_epoch_in_future
from utils.decorators import time_execution
from utils.exceptions import ResourceNotFoundError, ValidationError
from utils.image_processing import ImageProcessor
from utils.sas_tokens import SASTokenGenerator

logger = logging.getLogger(__name__)


class ImagesService:
    """
    Service to handle image related operations including upload, analysis, and indexing.
    """

    @classmethod
    def _validate_file(cls, file: FileStorage):
        """
        Validate the uploaded file.

        Args:
            file: The file object to validate.

        Raises:
            ValidationError: If validation fails.
        """
        logger.debug(
            f"Validating file: {file.filename}, content_type: {file.content_type}"
        )

        if file.filename is None or file.filename == "":
            logger.warning("❌ Validation failed: No filename provided")
            raise ValidationError(message=ErrorMessages.NO_SELECTED_FILE)

        if file.content_type and not file.content_type.startswith("image/"):
            logger.warning(
                f"❌ Validation failed: Invalid content type {file.content_type}"
            )
            raise ValidationError(message=ErrorMessages.INVALID_IMAGE_TYPE)

        logger.debug(f"✅ File validation passed for: {file.filename}")

    @classmethod
    @time_execution
    async def _process_single_image_logic(
        cls,
        file_data: bytes,
        filename: str,
        image_hash: Optional[str] = None,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
        save_in_ai_search: Optional[bool] = True,
    ) -> Image:
        """
        Shared logic for processing a single image.
        """
        logger.info(
            f"🔧 Processing single image logic for: {filename}, file_size: {len(file_data)} bytes"
        )

        # 1. Convert to WebP
        try:
            logger.info(f"   Converting image {filename} to WebP...")
            # Offload CPU-bound conversion to thread
            file_data = await asyncio.to_thread(
                ImageProcessor.optimize_image, file_data
            )
            filename = filename.rsplit(".", 1)[0] + ".webp"
            logger.info(f"   Converted to WebP. New size: {len(file_data)} bytes")
        except Exception as e:
            logger.warning(
                f"   Failed to convert to WebP: {e}. Proceeding with original image."
            )

        # 2. Upload to Azure Storage (Offload blocking IO)
        storage_service = await AzureStorageService.create()
        logger.info(f"   Uploading image {filename} to Azure Storage...")

        # Run synchronous upload in a separate thread
        image_id, blob_name = await storage_service.upload_image(file_data, filename)

        logger.info(
            f"✅ Image uploaded successfully. Image ID: {image_id}, Blob: {blob_name}"
        )

        # 3. Parallel Execution: Generate Thumbnails & Analyze with Azure Vision
        logger.info("   Starting parallel tasks: Thumbnails & Vision Analysis...")

        # Prepare arguments for parallel execution
        vision_service = AzureVisionService()
        sas_url, expiry = storage_service.generate_sas_url(
            blob_name, "images", expiry_hours=24
        )

        # Execute both tasks concurrently
        thumbnail_blobs, analysis = await asyncio.gather(
            storage_service.generate_and_upload_thumbnails(file_data, image_id),
            vision_service.analyze_fashion_image(sas_url),
        )

        logger.info(f"✅ Thumbnails generated: {list(thumbnail_blobs.keys())}")
        logger.info("✅ Azure Vision analysis completed")

        thumbnail_urls = {}
        for size, blob in thumbnail_blobs.items():
            url, _ = storage_service.generate_sas_url(
                blob, "thumbnails", expiry_hours=24
            )
            thumbnail_urls[size] = url

        logger.info(f"Generated SAS URL for image with 24h expiry")

        search_document = ImageMetadata(
            image_id=image_id,
            conversation_id=[conversation_id] if conversation_id else [],
            collection_id=[collection_id] if collection_id else [],
            image_url=sas_url,
            description=analysis.description,
            detailed_description=analysis.detailed_description,
            item_type=analysis.item_type,
            category=analysis.category,
            tags=analysis.tags,
            colors=analysis.colors,
            style=analysis.style,
            season=analysis.season,
            occasion=analysis.occasion,
            material=analysis.material,
            brand=analysis.brand,
            fabric=analysis.fabric,
            pattern=analysis.pattern,
            primary_color=analysis.primary_color,
            shade=analysis.shade,
            upload_timestamp=datetime.now(timezone.utc).isoformat(),
            filename=filename,
            original_blob=blob_name,
            thumbnails=[
                {"size": size, "url": url} for size, url in thumbnail_urls.items()
            ],
            expiry=expiry,
            hash=image_hash,
        )

        # 4. Index in Azure Search (Background Task)
        # We don't want to wait for indexing to complete before returning the response
        async def _background_indexing():
            try:
                search_service = await AzureSearchService.create()
                logger.info("   Indexing document in Azure Search (Background)...")
                ai_search_image = AiSearchImage.from_image_metadata(search_document)
                await search_service.index_document(ai_search_image)
                logger.info("✅ Document indexed successfully (Background)")
            except Exception as e:
                logger.error(f"❌ Background indexing failed: {str(e)}", exc_info=True)

        if save_in_ai_search:
            asyncio.create_task(_background_indexing())

        logger.info(f"✅ Single image processing logic completed for: {filename}")
        logger.debug(f"Converting search document to image model")
        image = search_document.to_image_model()
        image.hash = image_hash
        return image

    @classmethod
    @time_execution
    async def find_similar_image(
        cls, image_data: bytes
    ) -> Tuple[Optional[str], Optional[Image]]:
        db = get_db()
        images_collection = db.get_collection("images")

        image_hash = ImageProcessor.create_cryptographic_hash(image_data)

        if not image_hash:
            logger.warning("Image hash generation failed.")
            return image_hash, None

        existing_image = await images_collection.find_one(
            {"hash": image_hash}, projection={"hash": 0}
        )

        return image_hash, (
            Image.from_document(existing_image) if existing_image else None
        )

    @classmethod
    async def _process_single_image_upload(
        cls,
        file: FilePayload,
        conversation: Optional[Conversation] = None,
        save_in_ai_search: Optional[bool] = True,
    ) -> BulkImageUploadResult:
        """
        Process a single image upload for a conversation.
        """
        filename = file.filename or "unknown"
        try:
            logger.debug(f"Processing conversation image: {filename}")

            if file.content_type is None or not file.content_type.startswith("image/"):
                logger.warning(
                    f"❌ Skipped {filename}: Invalid content type {file.content_type}"
                )
                return BulkImageUploadResult(
                    filename=filename,
                    status=BulkUploadStatus.FAILED,
                    message=ErrorMessages.INVALID_IMAGE_TYPE,
                )

            file_data = file.content
            logger.debug(f"Read {len(file_data)} bytes from {filename}")

            image_hash, existing_image = await cls.find_similar_image(file_data)

            if existing_image:
                logger.info(
                    f"✅ Skipped {filename}: Duplicate image found with ID {existing_image.image_id}"
                )
                return BulkImageUploadResult(
                    filename=filename,
                    status=BulkUploadStatus.DUPLICATE,
                    message="Duplicate image, upload skipped",
                    image=existing_image,
                )

            if len(file_data) > 10 * 1024 * 1024:
                logger.warning(
                    f"❌ Skipped {filename}: File size {len(file_data)} exceeds 10MB limit"
                )
                return BulkImageUploadResult(
                    filename=filename,
                    status=BulkUploadStatus.FAILED,
                    message=ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED,
                )

            result = await cls._process_single_image_logic(
                file_data=file_data,
                filename=filename,
                image_hash=image_hash,
                conversation_id=conversation.get_id() if conversation else None,
                save_in_ai_search=save_in_ai_search,
            )

            logger.info(
                f"✅ Successfully processed conversation image: {filename}, image_id: {result.image_id}"
            )

            return BulkImageUploadResult(
                filename=filename,
                status=BulkUploadStatus.SUCCESS,
                message="Uploaded successfully",
                image=result,
            )
        except Exception as e:
            logger.error(f"❌ Error processing {filename}: {str(e)}", exc_info=True)
            return BulkImageUploadResult(
                filename=filename, status=BulkUploadStatus.FAILED, message=str(e)
            )

    @classmethod
    async def _batch_upsert_images_to_db(
        cls,
        results: List[BulkImageUploadResult],
        conversation: Optional[Conversation] = None,
    ):
        """
        Batch insert or update images in the database after processing.
        """
        db = get_db()
        inserting_images: List[Dict[str, Any]] = []
        updating_images_count: Dict[str, int] = {}

        for r in results:
            if (
                r.status == BulkUploadStatus.SUCCESS
                or r.status == BulkUploadStatus.DUPLICATE
            ) and r.image is not None:
                image = r.image

                if r.status == BulkUploadStatus.DUPLICATE:
                    img_id = image.image_id
                    updating_images_count[img_id] = (
                        updating_images_count.get(img_id, 0) + 1
                    )
                    continue

                image.image_reference_count += 1
                image_dict = image.model_to_dict()
                inserting_images.append(image_dict)

        if inserting_images:
            images_collection = db.get_collection("images")
            await images_collection.insert_many(inserting_images)

        if updating_images_count:
            await cls.update_reference_counts(updating_images_count)

        if inserting_images and conversation:
            conversations_collection = db.get_collection("conversations")
            await conversations_collection.update_one(
                {"conversation_id": conversation.get_id()},
                {"$inc": {"image_count": len(inserting_images)}},
            )

    @classmethod
    @time_execution
    async def upload_and_analyse_images(
        cls,
        files: List[FilePayload],
        conversation: Optional[Conversation] = None,
        save_in_ai_search: Optional[bool] = True,
    ) -> BulkUploadResponse:
        logger.info(
            f"🚀 Starting image analysis and upload., Files count: {len(files)}"
        )

        tasks = [
            cls._process_single_image_upload(f, conversation, save_in_ai_search)
            for f in files
        ]
        logger.debug(f"Created {len(tasks)} tasks for image processing")

        results = await asyncio.gather(*tasks)
        logger.debug("All image tasks completed")

        successful = sum(1 for r in results if r.status == BulkUploadStatus.SUCCESS)
        failed = sum(1 for r in results if r.status != BulkUploadStatus.FAILED)

        logger.info(
            f"🏁 Image upload completed. Total: {len(files)}, Success: {successful}, Failed: {failed}"
        )

        asyncio.create_task(cls._batch_upsert_images_to_db(results, conversation))

        response = BulkUploadResponse(
            total=len(files),
            successful=successful,
            failed=failed,
            message=f"Processed {len(files)} images",
            results=results,
        )

        return response

    @classmethod
    async def stream_upload_and_analyse_images(
        cls, files: List[FilePayload], conversation: Optional[Conversation] = None
    ):
        yield f"data: {json.dumps({'type': 'status', 'message': 'Initializing Image Upload...'})}\n\n"

        tasks = [cls._process_single_image_upload(f, conversation) for f in files]
        results = await asyncio.gather(*tasks)

        successful = sum(1 for r in results if r.status == BulkUploadStatus.SUCCESS)
        failed = sum(1 for r in results if r.status == BulkUploadStatus.FAILED)

        yield f"data: {json.dumps({'type': 'status', 'message': str(len(results) - failed) + ' Images Processed Successfully'})}\n\n"

        asyncio.create_task(cls._batch_upsert_images_to_db(results, conversation))

        response = BulkUploadResponse(
            total=len(files),
            successful=successful,
            failed=failed,
            message=f"Processed {len(files)} images",
            results=results,
        )
        yield response

    @classmethod
    async def _ensure_image_access(cls, image_doc: Dict[str, Any]) -> Image:
        """
        Ensure the image document has a valid SAS token, regenerating it if necessary.
        Updates the database if a new token is generated.
        """
        image_id = image_doc["image_id"]
        expiry = image_doc.get("expiry")

        if is_epoch_in_future(expiry):
            return Image.from_document(image_doc)

        blob_name = image_doc.get("original_blob") or (
            image_id + "." + image_doc["filename"].split(".")[-1]
        )
        image_url, new_expiry = SASTokenGenerator.generate_sas_url(blob_name, "images")

        update_ops: Dict[str, Any] = {
            "original_url": image_url,
            "expiry": new_expiry,
        }

        db = get_db()
        images_collection = db.get_collection("images")
        await images_collection.update_one({"image_id": image_id}, {"$set": update_ops})

        image_doc.update(update_ops)
        return Image.from_document(image_doc)

    @classmethod
    @time_execution
    async def get_image_by_id(cls, image_id: str) -> Image:
        """
        Get an image by its ID.

        Args:
            image_id: The ID of the image to retrieve.

        Returns:
            ImageMetadata: The image metadata.
        """
        logger.info(f"Getting image by ID: {image_id}")
        db = get_db()

        images_collection = db["images"]
        image_doc = await images_collection.find_one(
            {"image_id": image_id}, projection={"hash": 0}
        )

        if image_doc is None:
            raise ResourceNotFoundError(message="Image not found")

        return await cls._ensure_image_access(image_doc)

    @classmethod
    @time_execution
    async def get_images_by_ids(cls, image_ids: List[str]) -> List[Image]:
        """
        Get multiple images by their IDs.

        Args:
            image_ids: A list of image IDs to retrieve.

        Returns:
            List[Image]: A list of image objects.
        """
        logger.info(f"Getting images by IDs: {image_ids}")
        if not image_ids:
            return []

        db = get_db()
        images_collection = db["images"]

        cursor = images_collection.find(
            {"image_id": {"$in": image_ids}}, projection={"hash": 0}
        )
        images_docs = await cursor.to_list(length=len(image_ids))

        results: List[Image] = []
        for image_doc in images_docs:
            results.append(await cls._ensure_image_access(image_doc))

        return results

    @classmethod
    async def ensure_fresh_images(cls, images: List[Image]) -> List[Image]:
        """
        Takes a list of images, checks their expiry, and ensures that all images have valid SAS tokens.
        If an image's token is expired or about to expire, it refetches the image (which regenerates the token).
        The returned list maintains the original order of the input images.

        Args:
            images: List of Image objects.

        Returns:
            List[Image]: List of Image objects with valid tokens, in the same order.
        """
        if not images:
            return []

        expired_indices: List[int] = []
        expired_image_ids: List[str] = []

        # 1. Identify expired images
        for idx, img in enumerate(images):
            # Check if expiry is present and valid. logic: is_epoch_in_future returns False if expired.
            # We treat None expiry as expired/invalid to be safe, or if it's in the past.
            if not img.expiry or not is_epoch_in_future(img.expiry):
                expired_indices.append(idx)
                expired_image_ids.append(img.image_id)

        # Optimization: If no images are expired, return original list immediately
        if not expired_image_ids:
            return images

        logger.info(
            f"ensure_fresh_images: Refetching {len(expired_image_ids)} expired images out of {len(images)}."
        )

        # 2. Batch fetch refreshed images
        refreshed_images_list = await cls.get_images_by_ids(expired_image_ids)
        refreshed_map = {img.image_id: img for img in refreshed_images_list}

        # 3. Reconstruct the list preserving order
        # We start with a shallow copy of the original list to modify it
        result_images = list(images)

        for idx, old_img in zip(expired_indices, [images[i] for i in expired_indices]):
            # If we successfully fetched the fresh image, replace it
            if old_img.image_id in refreshed_map:
                result_images[idx] = refreshed_map[old_img.image_id]
            else:
                # Fallback: keep the old one (or could remove it?)
                # Keeping the old one is safer than crashing or shrinking the list unexpectedly,
                # ensuring the length matches.
                logger.warning(
                    f"ensure_fresh_images: Could not refresh image {old_img.image_id}. Keeping original."
                )

        return result_images

    @staticmethod
    async def update_reference_counts(
        image_id_dict: dict[str, int], increment: bool = True
    ):
        if not image_id_dict:
            return

        db = get_db()

        images_collection = db.get_collection("images")
        operations = [
            UpdateOne(
                {"image_id": img_id},
                {"$inc": {"image_reference_count": count * 1 if increment else -1}},
            )
            for img_id, count in image_id_dict.items()
        ]
        await images_collection.bulk_write(operations)

    @classmethod
    @time_execution
    async def get_collection_images(cls, collection_id: str) -> List[Image]:
        db = get_db()

        collections_collection = db.get_collection("collections")
        images_collection = db.get_collection("images")

        collection_exists = await collections_collection.find_one(
            {"collection_id": collection_id}, projection={"_id": 1}
        )

        if not collection_exists:
            raise ResourceNotFoundError()

        query_filter = {"collection_ids": collection_id}

        cursor = images_collection.find(query_filter).sort("uploaded_at", -1)

        total_count, image_docs = await asyncio.gather(
            images_collection.count_documents(query_filter),
            cursor.to_list(),
        )

        if total_count == 0:
            logger.info("No images found in this collection")
            return []

        images = await cls.ensure_fresh_images(
            [Image.from_document(doc) for doc in image_docs]
        )

        return images

    @classmethod
    @time_execution
    async def get_conversation_images(cls, conversation_id: str) -> List[Image]:
        db = get_db()

        messages_collection = db.get_collection("messages")

        messages_cursor = messages_collection.find(
            filter={"conversation_id": conversation_id},
            projection={"_id": 0, "images": 1},
        )

        images_set: Set[str] = set()

        messages_list = await messages_cursor.to_list()

        for msg in messages_list:
            for img_id in msg["images"]:
                images_set.add(img_id)

        images = await cls.get_images_by_ids(list(images_set))

        return images

    @classmethod
    @time_execution
    async def get_images_from_source(
        cls, source_id: str, source_type: ImageSourceType
    ) -> List[Image]:
        if source_type == ImageSourceType.COLLECTION:
            return await cls.get_collection_images(source_id)

        return await cls.get_conversation_images(source_id)

    @classmethod
    @time_execution
    async def get_images_map_by_ids(cls, image_ids: List[str]) -> Dict[str, Image]:
        """
        Get a map of image ID to Image object for a list of image IDs.
        Handles checking for image expiry and refreshing if needed.

        Args:
            image_ids: List of image IDs to retrieve.

        Returns:
            Dict[str, Image]: Dictionary mapping image ID to Image object.
        """
        if not image_ids:
            return {}

        # Remove duplicates
        unique_ids = list(set(image_ids))

        images = await cls.get_images_by_ids(unique_ids)

        return {img.image_id: img for img in images}
