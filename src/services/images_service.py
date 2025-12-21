import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from werkzeug.datastructures import FileStorage

from database import get_db
from models.conversations_model import Conversation
from models.image_model import (
    AiSearchImage,
    BulkImageUploadResult,
    BulkUploadStatus,
    ConversationImagesUploadResponse,
    Image,
    ImageMetadata,
    ImageProperties,
)
from services.azure_search_service import AzureSearchService
from services.azure_storage_service import AzureStorageService
from services.azure_vision_service import AzureVisionService
from utils.constants import ErrorMessages, ThumbnailSizes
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
    async def _process_single_image_logic(
        self,
        file_data: bytes,
        filename: str,
        designer_id: str,
        image_hash: Optional[str] = None,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
    ) -> Image:
        """
        Shared logic for processing a single image.
        """
        logger.info(
            f"🔧 Processing single image logic for: {filename}, designer_id: {designer_id}, file_size: {len(file_data)} bytes"
        )

        image_properties = ImageProperties()

        # 1. Convert to WebP
        try:
            logger.info(f"   Converting image {filename} to WebP...")
            file_data, image_properties = ImageProcessor.convert_to_webp(file_data)
            filename = filename.rsplit(".", 1)[0] + ".webp"
            logger.info(f"   Converted to WebP. New size: {len(file_data)} bytes")
        except Exception as e:
            logger.warning(
                f"   Failed to convert to WebP: {e}. Proceeding with original image."
            )

        # 2. Upload to Azure Storage (Offload blocking IO)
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
        sas_url, expiry = storage_service.generate_sas_url(
            blob_name, "images", expiry_hours=24
        )

        # Execute both tasks concurrently
        thumbnail_blobs, analysis = await asyncio.gather(
            asyncio.to_thread(
                storage_service.generate_and_upload_thumbnails, file_data, image_id
            ),
            vision_service.analyze_fashion_image(sas_url),
        )

        logger.info(f"✅ Thumbnails generated: {list(thumbnail_blobs.keys())}")
        logger.info("✅ Azure Vision analysis completed")

        thumbnail_urls = {
            size: storage_service.generate_sas_url(blob, "thumbnails", expiry_hours=24)[
                0
            ]
            for size, blob in thumbnail_blobs.items()
        }
        logger.debug(f"Generated SAS URL for image with 24h expiry")

        search_document = ImageMetadata(
            image_id=image_id,
            conversation_id=conversation_id,
            collection_id=collection_id,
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
            designer_id=designer_id,
            upload_timestamp=datetime.now(timezone.utc).isoformat(),
            filename=filename,
            original_blob=blob_name,
            thumbnail_small=thumbnail_urls[ThumbnailSizes.SMALL],
            thumbnail_medium=thumbnail_urls[ThumbnailSizes.MEDIUM],
            thumbnail_large=thumbnail_urls[ThumbnailSizes.LARGE],
            expiry=expiry,
            aspect_ratio=image_properties.aspect_ratio,
            height=image_properties.height,
            width=image_properties.width,
            hash=image_hash,
        )

        search_service = AzureSearchService()

        # 4. Index in Azure Search (Background Task)
        # We don't want to wait for indexing to complete before returning the response
        async def _background_indexing():
            try:
                logger.info("   Indexing document in Azure Search (Background)...")
                await asyncio.to_thread(
                    search_service.index_document,
                    AiSearchImage.from_image_metadata(search_document),
                )
                logger.info("✅ Document indexed successfully (Background)")
            except Exception as e:
                logger.error(f"❌ Background indexing failed: {str(e)}", exc_info=True)

        asyncio.create_task(_background_indexing())

        logger.info(f"✅ Single image processing logic completed for: {filename}")
        logger.debug(f"Converting search document to image model")
        image = search_document.to_image_model()
        image.hash = image_hash
        return image

    @time_execution
    async def find_similar_image(
        self, image_data: bytes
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

    @time_execution
    async def upload_conversation_images(
        self, conversation: Conversation, files: List[FileStorage]
    ) -> ConversationImagesUploadResponse:
        logger.info(
            f"🚀 Starting conversation image upload. Conversation ID: {conversation.get_id()}, Files count: {len(files)}"
        )

        @time_execution
        async def process_single(file_storage: FileStorage):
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
                    return BulkImageUploadResult(
                        filename=filename,
                        status=BulkUploadStatus.FAILED,
                        message=ErrorMessages.INVALID_IMAGE_TYPE,
                    )

                file_data = file_storage.read()
                logger.debug(f"Read {len(file_data)} bytes from {filename}")

                image_hash, existing_image = await self.find_similar_image(file_data)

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

                result = await self._process_single_image_logic(
                    file_data=file_data,
                    filename=filename,
                    image_hash=image_hash,
                    conversation_id=conversation.get_id(),
                    designer_id=conversation.designer_id,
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

        tasks = [process_single(f) for f in files]
        logger.debug(f"Created {len(tasks)} tasks for conversation image processing")

        results = await asyncio.gather(*tasks)
        logger.debug("All conversation image tasks completed")

        successful = sum(1 for r in results if r.status == BulkUploadStatus.SUCCESS)
        failed = sum(1 for r in results if r.status != BulkUploadStatus.FAILED)

        logger.info(
            f"🏁 Conversation image upload completed. Conversation: {conversation.get_id()}, Total: {len(files)}, Success: {successful}, Failed: {failed}"
        )

        async def _background_images_to_db():
            db = get_db()

            inserting_images: List[Dict[str, Any]] = []
            updating_images: List[Dict[str, int | str]] = []

            for r in results:
                if (
                    r.status == BulkUploadStatus.SUCCESS
                    or r.status == BulkUploadStatus.DUPLICATE
                ) and r.image is not None:
                    image = r.image

                    if r.status == BulkUploadStatus.DUPLICATE:
                        updating_images.append(
                            {
                                "image_id": image.image_id,
                                "image_reference_count": image.image_reference_count
                                + 1,
                            }
                        )
                        continue

                    image.image_reference_count += 1
                    image_dict = image.model_to_dict()
                    inserting_images.append(image_dict)

            if inserting_images:
                images_collection = db.get_collection("images")
                await images_collection.insert_many(inserting_images)

            if updating_images:
                images_collection = db.get_collection("images")
                await images_collection.update_many(
                    {"image_id": {"$in": [i["image_id"] for i in updating_images]}},
                    {"$inc": {"image_reference_count": 1}},
                )

            if inserting_images or updating_images:
                conversations_collection = db.get_collection("conversations")
                await conversations_collection.update_one(
                    {"conversation_id": conversation.get_id()},
                    {"$inc": {"image_count": len(inserting_images)}},
                )

        asyncio.create_task(_background_images_to_db())

        response = ConversationImagesUploadResponse(
            conversation_id=conversation.get_id(),
            total=len(files),
            successful=successful,
            failed=failed,
            results=results,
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
        image = await images_collection.find_one(
            {"image_id": image_id}, projection={"hash": 0}
        )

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

        await images_collection.update_one(
            {"image_id": image_id}, {"$set": update_image_operation}
        )

        updated_image = Image.from_document(image)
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
        cursor = images_collection.find(
            {"image_id": {"$in": image_ids}}, projection={"hash": 0}
        )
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

            # Update DB
            await images_collection.update_one(
                {"image_id": image_id}, {"$set": update_ops}
            )

            # Update local doc
            image_doc.update(update_ops)
            results.append(Image.from_document(image_doc))

        return results
