import asyncio
import concurrent.futures
import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from werkzeug.datastructures import FileStorage

from database import get_db
from models.image_model import (BulkImageUploadResult, BulkUploadResponse,
                                ConversationImagesUploadResponse,
                                ExtraImageMetadata, ImageMetadata,
                                ImageResponse, ImageUploadResponse)
from services import conversation_service
from services.azure_search_service import AzureSearchService
from services.azure_storage_service import AzureStorageService
from services.azure_vision_service import AzureVisionService
from utils.constants import ErrorMessages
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

    async def process_image_upload(self, file: FileStorage, designer_id: str) -> ImageUploadResponse:
        """
        Process the image upload: upload to storage, analyze content, and index metadata.

        Args:
            file: The image file to upload.
            designer_id: The ID of the designer uploading the image.

        Returns:
            ImageUploadResponse: Object containing upload details and analysis results.

        Raises:
            ValidationError: If file validation fails.
        """
        logger.info(f"🚀 Starting image upload processing for file: {file.filename}")

        # 1. Validate File
        self._validate_file(file)

        filename = file.filename or ""
        file_data = file.read()
        logger.info(f"   File size: {len(file_data)} bytes")

        if len(file_data) > 10 * 1024 * 1024:
            logger.warning("❌ Validation failed: File size exceeds limit")
            raise ValidationError(message=ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED)

        try:
            result =  await self._process_single_image_logic(
                file_data=file_data,
                filename=filename,
                designer_id=designer_id
            )
            return result
        except Exception as e:
            logger.error(f"❌ Error processing image upload: {str(e)}", exc_info=True)
            raise e

    def _validate_file(self, file: FileStorage):
        """
        Validate the uploaded file.

        Args:
            file: The file object to validate.

        Raises:
            ValidationError: If validation fails.
        """
        logger.debug(f"Validating file: {file.filename}, content_type: {file.content_type}")

        if file.filename is None or file.filename == '':
            logger.warning("❌ Validation failed: No filename provided")
            raise ValidationError(message=ErrorMessages.NO_SELECTED_FILE)

        if file.content_type and not file.content_type.startswith('image/'):
            logger.warning(f"❌ Validation failed: Invalid content type {file.content_type}")
            raise ValidationError(message=ErrorMessages.INVALID_IMAGE_TYPE)

        logger.debug(f"✅ File validation passed for: {file.filename}")

    async def _process_single_image_logic(self, file_data: bytes, filename: str, designer_id: str, callback: Optional[Callable[[ImageMetadata, ExtraImageMetadata], Awaitable[None]]] = None) -> ImageUploadResponse:
        """
        Shared logic for processing a single image.
        """
        logger.info(f"🔧 Processing single image logic for: {filename}, designer_id: {designer_id}, file_size: {len(file_data)} bytes")

        # 1.5 Calculate Aspect Ratio
        aspect_ratio = ImageProcessor.get_aspect_ratio(file_data)
        logger.info(f"   Image Aspect Ratio: {aspect_ratio}")

        # 2. Upload to Azure Storage
        storage_service = AzureStorageService()
        logger.info(f"   Uploading image {filename} to Azure Storage...")
        image_id, blob_name = storage_service.upload_image(file_data, filename)
        logger.info(f"✅ Image uploaded successfully. Image ID: {image_id}, Blob: {blob_name}")

        logger.info("   Generating and uploading thumbnails...")
        thumbnail_blobs = await asyncio.to_thread(
            storage_service.generate_and_upload_thumbnails,
            file_data,
            image_id
        )
        logger.info(f"✅ Thumbnails generated: {list(thumbnail_blobs.keys())}")

        # 3. Analyze with Azure Vision
        vision_service = AzureVisionService()
        sas_url, _ = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=2)

        logger.info("   Starting Azure Vision analysis...")
        analysis = await vision_service.analyze_fashion_image(sas_url)
        logger.info("✅ Azure Vision analysis completed")

        metadata = vision_service.extract_fashion_metadata(analysis, filename)
        logger.debug(f"Extracted metadata - Type: {metadata.item_type}, Category: {metadata.category}, Style: {metadata.style}")

        # 4. Index in Azure Search
        search_service = AzureSearchService()

        colors_str = ', '.join(analysis.colors) if analysis.colors else 'unknown'
        tags_str = ', '.join(analysis.tags) if analysis.tags else ''
        detailed_description = f"{analysis.description}. Tags: {tags_str}. Colors: {colors_str}"
        logger.debug(f"Detailed description: {detailed_description[:100]}...")

        original_url, original_expiry = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=24)
        logger.debug(f"Generated SAS URL for image with 24h expiry")

        search_document = ImageMetadata(
            image_id=image_id,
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
            designer_id=designer_id,
            upload_timestamp=datetime.now(timezone.utc).isoformat(),
            filename=filename,
            original_blob=blob_name,
            thumbnail_small=thumbnail_blobs['small'],
            thumbnail_medium=thumbnail_blobs['medium'],
            thumbnail_large=thumbnail_blobs['large'],
        )

        extra_metadata = ExtraImageMetadata(
            aspect_ratio=aspect_ratio,
            expiry=original_expiry
        )

        logger.info("   Indexing document in Azure Search...")
        search_service.index_document(search_document)
        logger.info("✅ Document indexed successfully")

        # 5. Prepare Response Data
        thumbnail_urls = {
            size: storage_service.generate_sas_url(blob, 'thumbnails', expiry_hours=24)[0]
            for size, blob in thumbnail_blobs.items()
        }

        if callback is not None:
            logger.debug(f"Executing callback for image_id: {image_id}")
            if asyncio.iscoroutinefunction(callback):
                await callback(search_document, extra_metadata)
            else:
                callback(search_document, extra_metadata)
            logger.debug("Callback execution completed")

        logger.info(f"✅ Single image processing logic completed for: {filename}")
        return ImageUploadResponse(
            image_id=image_id,
            analysis=analysis,
            original_url=original_url,
            thumbnail_urls=thumbnail_urls,
            extra_metadata=extra_metadata,
            message="Image processed successfully"
        )

    async def process_bulk_image_upload(self, designer_id: str, files: List[FileStorage]):
        logger.info(f"🚀 Starting bulk upload for {len(files)} images")

        async def process_single_image(file_storage):
            filename = file_storage.filename or "unknown"
            try:
                logger.info(f"   Processing file: {filename}")
                if not file_storage.content_type.startswith('image/'):
                    logger.warning(f"❌ Skipped {filename}: Not an image")
                    return BulkImageUploadResult(filename=filename, status="failed", message=ErrorMessages.INVALID_IMAGE_TYPE)

                file_data = file_storage.read()
                if len(file_data) > 10 * 1024 * 1024:
                    logger.warning(f"❌ Skipped {filename}: Size exceeds limit")
                    return BulkImageUploadResult(filename=filename, status="failed", message=ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED)

                # Use shared logic
                result = await self._process_single_image_logic(
                    file_data=file_data,
                    filename=filename,
                    designer_id=designer_id
                )

                logger.info(f"Result process_single_image_logic: {result}")

                thumbnail_url = result.thumbnail_urls['medium']

                logger.info(f"✅ Successfully processed {filename}")
                return BulkImageUploadResult(
                    filename=filename, image_id=result.image_id, status="success",
                    message="Uploaded successfully", thumbnail_url=thumbnail_url
                )
            except Exception as e:
                logger.error(f"❌ Error processing {filename}: {str(e)}", exc_info=True)
                return BulkImageUploadResult(filename=filename, status="failed", message=str(e))

        tasks = [process_single_image(f) for f in files]
        results = await asyncio.gather(*tasks)

        successful = sum(1 for r in results if r.status == "success")
        failed = sum(1 for r in results if r.status != "success")

        logger.info(f"🏁 Bulk upload completed. Total: {len(files)}, Success: {successful}, Failed: {failed}")

        response = BulkUploadResponse(
            total=len(files), successful=successful, failed=failed,
            results=results, message=f"Processed {len(files)} images"
        )
        return response

    async def upload_conversation_images(self, conversation_id: str, files: List[FileStorage]) -> ConversationImagesUploadResponse:
        logger.info(f"🚀 Starting conversation image upload. Conversation ID: {conversation_id}, Files count: {len(files)}")

        conversation = await conversation_service.get_conversation_by_id(conversation_id)
        logger.debug(f"Retrieved conversation for designer_id: {conversation.designer_id}")

        async def add_image_to_conversation_images(search_document: ImageMetadata, extra_metadata: ExtraImageMetadata):
            await conversation_service.add_conversation_image(conversation_id=conversation.get_id(), image_data=search_document, extra_metadata=extra_metadata)

        async def process_single(file_storage: FileStorage):
            filename = file_storage.filename or "unknown"
            try:
                logger.debug(f"Processing conversation image: {filename}")

                if file_storage.content_type is None or not file_storage.content_type.startswith('image/'):
                    logger.warning(f"❌ Skipped {filename}: Invalid content type {file_storage.content_type}")
                    return BulkImageUploadResult(filename=filename, status="failed", message=ErrorMessages.INVALID_IMAGE_TYPE)

                file_data = file_storage.read()
                logger.debug(f"Read {len(file_data)} bytes from {filename}")

                if len(file_data) > 10 * 1024 * 1024:
                    logger.warning(f"❌ Skipped {filename}: File size {len(file_data)} exceeds 10MB limit")
                    return BulkImageUploadResult(filename=filename, status="failed", message=ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED)

                result = await self._process_single_image_logic(
                    file_data=file_data,
                    filename=filename,
                    designer_id=conversation.designer_id,
                    callback=add_image_to_conversation_images
                )

                logger.info(f"✅ Successfully processed conversation image: {filename}, image_id: {result.image_id}")

                return BulkImageUploadResult(
                    filename=filename,
                    image_id=result.image_id,
                    status="success",
                    message="Uploaded successfully",
                    thumbnail_url=result.thumbnail_urls["medium"],
                    extra_metadata=result.extra_metadata
                )
            except Exception as e:
                logger.error(f"❌ Error processing {filename}: {str(e)}", exc_info=True)
                return BulkImageUploadResult(filename=filename, status="failed", message=str(e))

        tasks = [process_single(f) for f in files]
        logger.debug(f"Created {len(tasks)} tasks for conversation image processing")

        results = await asyncio.gather(*tasks)
        logger.debug("All conversation image tasks completed")

        successful = sum(1 for r in results if r.status == "success")
        failed = sum(1 for r in results if r.status != "success")

        logger.info(f"🏁 Conversation image upload completed. Conversation: {conversation_id}, Total: {len(files)}, Success: {successful}, Failed: {failed}")

        response = ConversationImagesUploadResponse(
            conversation_id=conversation_id, total=len(files), successful=successful,
            failed=failed, results=results,
            message=f"Processed {len(files)} images"
        )

        return response

    async def get_image_by_id(self, image_id: str):
        """
        Get an image by its ID.

        Args:
            image_id: The ID of the image to retrieve.

        Returns:
            ImageMetadata: The image metadata.
        """
        logger.info(f"Getting image by ID: {image_id}")
        db = get_db()

        conversation_images_collection = db["conversation_images"]
        image = await conversation_images_collection.find_one({"image_id": image_id})

        if image is None:
            raise ResourceNotFoundError(message="Image not found")

        expiry = image.get("expiry")
        if expiry is not None and expiry > datetime.now().timestamp():
            return ImageResponse(
                image_id=image_id,
                url=image["original_url"],
                expiry=expiry,
                aspect_ratio=image.get("aspect_ratio")
            )

        blob_name = image_id + "." + image["filename"].split(".")[-1]
        image_url, expiry = SASTokenGenerator.generate_sas_url(blob_name, "images")

        update_image_operation: Dict[str, str | int | float] = {
            "original_url": image_url,
            "expiry": expiry
        }

        aspect_ratio = image.get("aspect_ratio")

        if aspect_ratio is None:
            logger.info(f"Aspect ratio missing for image {image_id}. Calculating and updating DB.")
            try:
                aspect_ratio = ImageProcessor.get_aspect_ratio(image_url)
                if aspect_ratio:
                    update_image_operation["aspect_ratio"] = aspect_ratio
            except Exception as e:
                logger.error(f"Failed to calculate aspect ratio for image {image_id}: {e}")
                aspect_ratio = None

        await conversation_images_collection.update_one({"image_id": image_id}, {"$set": update_image_operation})

        return ImageResponse(image_id=image_id, url=image_url, aspect_ratio=aspect_ratio, expiry=expiry)
