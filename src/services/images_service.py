import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from werkzeug.datastructures import FileStorage

from database import get_db
from models.conversations_model import Conversation
from models.image_model import (
    BulkImageUploadResult,
    ConversationImagesUploadResponse,
    ExtraImageMetadata,
    Image,
    ImageMetadata,
)
from services import conversation_service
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

    def __init__(self):
        pass

    def _validate_file(self, file: FileStorage):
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

    @time_execution
    async def _process_image_async(
        self,
        file_data: bytes,
        filename: str,
        designer_id: str,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
    ) -> Tuple[ImageMetadata, ExtraImageMetadata]:
        """
        Shared logic for processing a single image asynchronously.
        Returns metadata instead of the DB model.
        """
        logger.info(
            f"🔧 Processing single image logic for: {filename}, designer_id: {designer_id}, file_size: {len(file_data)} bytes"
        )

        # 1. Convert to WebP (CPU Bound - Offload to thread)
        try:
            logger.info(f"   Optimizing and converting image {filename} to WebP...")
            file_data = await asyncio.to_thread(
                ImageProcessor.optimize_image, file_data
            )
            filename = filename.rsplit(".", 1)[0] + ".webp"
            logger.info(f"   Optimized to WebP. New size: {len(file_data)} bytes")
        except Exception as e:
            logger.warning(
                f"   Failed to optimize to WebP: {e}. Proceeding with original image."
            )

        # 1.5 Calculate Aspect Ratio (CPU Bound - Offload to thread)
        aspect_ratio = await asyncio.to_thread(
            ImageProcessor.get_aspect_ratio, file_data
        )
        logger.info(f"   Image Aspect Ratio: {aspect_ratio}")

        # 2. Upload to Azure Storage (IO Bound - Offload to thread)
        storage_service = AzureStorageService()
        logger.info(f"   Uploading image {filename} to Azure Storage...")

        # Run synchronous upload in a separate thread
        image_id, blob_name = await asyncio.to_thread(
            storage_service.upload_image, file_data, filename
        )

        logger.info(
            f"✅ Image uploaded successfully. Image ID: {image_id}, Blob: {blob_name}"
        )

        # 3. Parallel Execution: Generate Thumbnails & Analyze with Azure Vision
        logger.info("   Starting parallel tasks: Thumbnails & Vision Analysis...")

        # Prepare arguments for parallel execution
        vision_service = AzureVisionService()
        sas_url, _ = storage_service.generate_sas_url(
            blob_name, "images", expiry_hours=2
        )

        # Execute both tasks concurrently
        results = await asyncio.gather(
            asyncio.to_thread(
                storage_service.generate_and_upload_thumbnails, file_data, image_id
            ),
            vision_service.analyze_fashion_image(sas_url),
        )

        thumbnail_blobs, analysis = results[0], results[1]

        logger.info(f"✅ Thumbnails generated: {list(thumbnail_blobs.keys())}")
        logger.info("✅ Azure Vision analysis completed")

        metadata = vision_service.extract_fashion_metadata(analysis, filename)
        logger.debug(
            f"Extracted metadata - Type: {metadata.item_type}, Category: {metadata.category}, Style: {metadata.style}"
        )

        # 4. Index in Azure Search
        search_service = AzureSearchService()

        colors_str = ", ".join(analysis.colors) if analysis.colors else "unknown"
        tags_str = ", ".join(analysis.tags) if analysis.tags else ""
        detailed_description = (
            f"{analysis.description}. Tags: {tags_str}. Colors: {colors_str}"
        )
        logger.debug(f"Detailed description: {detailed_description[:100]}...")

        original_url, original_expiry = storage_service.generate_sas_url(
            blob_name, "images", expiry_hours=24
        )
        logger.debug(f"Generated SAS URL for image with 24h expiry")

        search_document = ImageMetadata(
            image_id=image_id,
            conversation_id=conversation_id,
            collection_id=collection_id,
            image_url=original_url,
            description=analysis.description,
            detailed_description=detailed_description,
            item_type=metadata.item_type,
            category=metadata.category,
            tags=analysis.tags,
            colors=analysis.colors,
            style=metadata.style,
            season=metadata.season,
            occasion=metadata.occasion,
            material=metadata.material,
            brand=metadata.brand,
            fabric=metadata.fabric,
            pattern=metadata.pattern,
            primary_color=metadata.primary_color,
            shade=metadata.shade,
            designer_id=designer_id,
            upload_timestamp=datetime.now(timezone.utc).isoformat(),
            filename=filename,
            original_blob=blob_name,
            thumbnail_small=thumbnail_blobs["small"],
            thumbnail_medium=thumbnail_blobs["medium"],
            thumbnail_large=thumbnail_blobs["large"],
        )

        extra_metadata = ExtraImageMetadata(
            aspect_ratio=aspect_ratio, expiry=original_expiry
        )

        # 4. Index in Azure Search (Background Task)
        # We don't want to wait for indexing to complete before returning the response
        async def _background_indexing():
            try:
                logger.info("   Indexing document in Azure Search (Background)...")
                await asyncio.to_thread(search_service.index_document, search_document)
                logger.info("✅ Document indexed successfully (Background)")
            except Exception as e:
                logger.error(f"❌ Background indexing failed: {str(e)}", exc_info=True)

        asyncio.create_task(_background_indexing())

        logger.info(f"✅ Single image processing logic completed for: {filename}")
        return search_document, extra_metadata

    @time_execution
    async def _process_single_image_logic(
        self,
        file_data: bytes,
        filename: str,
        designer_id: str,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
        callback: Optional[
            Callable[[ImageMetadata, ExtraImageMetadata], Awaitable[None]]
        ] = None,
    ) -> Image:
        """
        Wrapper for backward compatibility.
        """
        search_document, extra_metadata = await self._process_image_async(
            file_data, filename, designer_id, conversation_id, collection_id
        )

        if callback is not None:
            logger.debug(f"Executing callback for image_id: {search_document.image_id}")
            if asyncio.iscoroutinefunction(callback):
                await callback(search_document, extra_metadata)
            else:
                callback(search_document, extra_metadata)
            logger.debug("Callback execution completed")

        logger.debug(f"Converting search document to image model")
        return search_document.to_image_model(extra_metadata)

    @time_execution
    async def upload_conversation_images(
        self, conversation: Conversation, files: List[FileStorage]
    ) -> ConversationImagesUploadResponse:
        logger.info(
            f"🚀 Starting conversation image upload. Conversation ID: {conversation.get_id()}, Files count: {len(files)}"
        )

        async def process_single(
            file_storage: FileStorage,
        ) -> Tuple[
            BulkImageUploadResult, Optional[ImageMetadata], Optional[ExtraImageMetadata]
        ]:
            filename = file_storage.filename or "unknown"
            try:
                logger.debug(f"Processing conversation image: {filename}")

                if (
                    file_storage.content_type is None
                    or not file_storage.content_type.startswith("image/")
                ):
                    logger.warning(
                        f"❌ Skipped {filename}: Invalid content type {file_storage.content_type}"
                    )
                    return (
                        BulkImageUploadResult(
                            filename=filename,
                            status="failed",
                            message=ErrorMessages.INVALID_IMAGE_TYPE,
                        ),
                        None,
                        None,
                    )

                file_data = file_storage.read()
                logger.debug(f"Read {len(file_data)} bytes from {filename}")

                if len(file_data) > 10 * 1024 * 1024:
                    logger.warning(
                        f"❌ Skipped {filename}: File size {len(file_data)} exceeds 10MB limit"
                    )
                    return (
                        BulkImageUploadResult(
                            filename=filename,
                            status="failed",
                            message=ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED,
                        ),
                        None,
                        None,
                    )

                search_doc, extra_meta = await self._process_image_async(
                    file_data=file_data,
                    filename=filename,
                    conversation_id=conversation.get_id(),
                    designer_id=conversation.designer_id,
                )

                # Return the processed data but don't convert to Image model yet
                # We will do bulk insert later
                # But wait, BulkImageUploadResult expects 'image' which is 'Image' model.
                # Use a temporary placeholder or attach metadata to result?
                # Actually, I can convert to Image model here but NOT save to DB yet.
                # However, the BulkImageUploadResult needs an `Image` object.
                # `search_doc.to_image_model(extra_meta)` creates an ephemeral Image (not saved).
                # That fits. But we need the metadata to pass to bulk insert.

                # Let's attach metadata to the result or return it separately?
                # Since we are inside `process_single`, we can return a tuple or a specialized result.
                # But `tasks` expects `process_single` to return `BulkImageUploadResult`.

                # I'll modify process_single to return (BulkImageUploadResult, Optional[ImageMetadata], Optional[ExtraImageMetadata])
                img_model = search_doc.to_image_model(extra_meta)

                return (
                    BulkImageUploadResult(
                        filename=filename,
                        status="success",
                        message="Uploaded successfully",
                        image=img_model,
                    ),
                    search_doc,
                    extra_meta,
                )

            except Exception as e:
                logger.error(f"❌ Error processing {filename}: {str(e)}", exc_info=True)
                return (
                    BulkImageUploadResult(
                        filename=filename, status="failed", message=str(e)
                    ),
                    None,
                    None,
                )

        # 1. Run all image processing in parallel
        tasks = [process_single(f) for f in files]
        logger.debug(f"Created {len(tasks)} tasks for conversation image processing")

        results_with_metadata = await asyncio.gather(*tasks)
        logger.debug("All conversation image tasks completed")

        final_results: List[BulkImageUploadResult] = []
        successful_metadata: List[ImageMetadata] = []
        successful_extra_metadata: List[ExtraImageMetadata] = []

        for res, meta, extra in results_with_metadata:
            final_results.append(res)
            if res.status == "success" and meta and extra:
                successful_metadata.append(meta)
                successful_extra_metadata.append(extra)

        # 2. Bulk Insert into Database
        if successful_metadata:
            logger.info(
                f"Inserting {len(successful_metadata)} images into database in bulk..."
            )
            await conversation_service.add_conversation_images_bulk(
                conversation.get_id(), successful_metadata, successful_extra_metadata
            )
            logger.info("✅ Bulk insert completed")

        successful_count = len(successful_metadata)
        failed_count = len(files) - successful_count

        logger.info(
            f"🏁 Conversation image upload completed. Conversation: {conversation.get_id()}, Total: {len(files)}, Success: {successful_count}, Failed: {failed_count}"
        )

        response = ConversationImagesUploadResponse(
            conversation_id=conversation.get_id(),
            total=len(files),
            successful=successful_count,
            failed=failed_count,
            results=final_results,
            message=f"Processed {len(files)} images",
        )

        return response

    @time_execution
    async def get_image_by_id(self, image_id: str) -> Image:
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
        image = await images_collection.find_one({"image_id": image_id})

        if image is None:
            raise ResourceNotFoundError(message="Image not found")

        expiry = image.get("expiry")
        if is_epoch_in_future(expiry):
            return Image.from_document(image)

        blob_name = image_id + "." + image["filename"].split(".")[-1]
        image_url, expiry = SASTokenGenerator.generate_sas_url(blob_name, "images")

        update_image_operation: Dict[str, str | int | float] = {
            "original_url": image_url,
            "expiry": expiry,
        }

        aspect_ratio = image.get("aspect_ratio")

        if aspect_ratio is None:
            logger.info(
                f"Aspect ratio missing for image {image_id}. Calculating and updating DB."
            )
            try:
                aspect_ratio = ImageProcessor.get_aspect_ratio(image_url)
                if aspect_ratio:
                    update_image_operation["aspect_ratio"] = aspect_ratio
            except Exception as e:
                logger.error(
                    f"Failed to calculate aspect ratio for image {image_id}: {e}"
                )
                aspect_ratio = None

        await images_collection.update_one(
            {"image_id": image_id}, {"$set": update_image_operation}
        )

        updated_image = Image.from_document(image)
        updated_image.aspect_ratio = aspect_ratio
        updated_image.expiry = expiry
        updated_image.original_url = image_url

        return updated_image

    @time_execution
    async def get_images_by_ids(self, image_ids: List[str]) -> List[Image]:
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

        # 1. Fetch all documents
        cursor = images_collection.find({"image_id": {"$in": image_ids}})
        images_docs = await cursor.to_list(length=len(image_ids))

        results: List[Image] = []

        # 2. Process each image (similar to get_image_by_id but in bulk/loop)
        # Note: Optimization could be done to bulk update DB, but for now we iterate to reuse logic or keep it simple.
        # Given SAS token generation might be fast enough, we do it per image.

        for image_doc in images_docs:
            image_id = image_doc["image_id"]
            expiry = image_doc.get("expiry")

            # Check if we need to regenerate SAS token
            if is_epoch_in_future(expiry):
                results.append(Image.from_document(image_doc))
                continue

            # Regenerate SAS token
            blob_name = image_doc.get("original_blob") or (
                image_id + "." + image_doc["filename"].split(".")[-1]
            )
            image_url, new_expiry = SASTokenGenerator.generate_sas_url(
                blob_name, "images"
            )

            update_ops: Dict[str, Any] = {
                "original_url": image_url,
                "expiry": new_expiry,
            }

            aspect_ratio = image_doc.get("aspect_ratio")
            if aspect_ratio is None:
                try:
                    # We use the new URL to calculate aspect ratio
                    aspect_ratio = ImageProcessor.get_aspect_ratio(image_url)
                    if aspect_ratio:
                        update_ops["aspect_ratio"] = aspect_ratio
                except Exception as e:
                    logger.error(
                        f"Failed to calculate aspect ratio for image {image_id}: {e}"
                    )

            # Update DB
            await images_collection.update_one(
                {"image_id": image_id}, {"$set": update_ops}
            )

            # Update local doc
            image_doc.update(update_ops)
            results.append(Image.from_document(image_doc))

        return results
