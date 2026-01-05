import logging
import uuid
from typing import Dict, Optional, Tuple

from azure.storage.blob import ContentSettings
from azure.storage.blob.aio import BlobServiceClient

from config import Config
from utils.image_processing import ImageProcessor
from utils.sas_tokens import SASTokenGenerator

logger = logging.getLogger(__name__)


class AzureStorageService:
    """Handle all Azure Blob Storage operations"""

    _instance: Optional["AzureStorageService"] = None
    blob_service_client: Optional[BlobServiceClient] = None
    images_container: str = "images"
    thumbnails_container: str = "thumbnails"

    @classmethod
    async def create(
        cls, ensure_containers: Optional[bool] = False
    ) -> "AzureStorageService":
        logger.info("Starting AzureStorageService initialization...")
        if cls._instance:
            logger.info("AzureStorageService instance already exists.")
            return cls._instance

        cls._instance = cls()
        cls._instance.blob_service_client = BlobServiceClient.from_connection_string(
            Config.AZURE_STORAGE_CONNECTION_STRING
        )
        if ensure_containers:
            await cls._instance._ensure_containers_exist()
        else:
            logger.info("Skipping container existence check (ensure_containers=False)")
        logger.info("AzureStorageService initialization complete.")
        return cls._instance

    async def _ensure_containers_exist(self):
        """Create containers if they don't exist (lazy creation)"""
        if not self.blob_service_client:
            raise ValueError("Blob service client not initialized")
        try:
            for container_name in [self.images_container, self.thumbnails_container]:
                try:
                    container_client = self.blob_service_client.get_container_client(
                        container_name
                    )
                    await container_client.create_container()
                    logger.info(f"Container created: {container_name}")
                except Exception as e:
                    if (
                        "ContainerAlreadyExists" in str(e)
                        or "already exists" in str(e).lower()
                    ):
                        pass
                    else:
                        raise e
        except Exception as e:
            logger.error(f"Error ensuring containers exist: {str(e)}", exc_info=True)
            raise e

    async def upload_image(self, file_data: bytes, filename: str) -> Tuple[str, str]:
        """
        Upload image to blob storage.
        Enforces WebP conversion for all images.

        Args:
            file_data: Image data as bytes
            filename: Original filename

        Returns:
            Tuple of (image_id, blob_name)
        """
        if not self.blob_service_client:
            raise ValueError("Blob service client not initialized")

        try:
            logger.info(f"Converting image {filename} to WebP before upload...")

            image_id = str(uuid.uuid4())
            blob_name = f"{image_id}.webp"

            blob_client = self.blob_service_client.get_blob_client(
                container=self.images_container, blob=blob_name
            )

            content_settings = ContentSettings(content_type="image/webp")
            await blob_client.upload_blob(
                file_data, overwrite=True, content_settings=content_settings
            )

            logger.info(f"Image uploaded as WebP: {blob_name}")
            return image_id, blob_name
        except Exception as e:
            logger.error(f"Failed to upload image: {str(e)}", exc_info=True)
            raise Exception(f"Failed to upload image: {str(e)}")

    async def generate_and_upload_thumbnails(
        self, image_data: bytes, image_id: str
    ) -> Dict[str, str]:
        """
        Generate and upload thumbnails for an image

        Args:
            image_data: Original image data
            image_id: Unique image identifier

        Returns:
            Dictionary with thumbnail URLs (small, medium, large)
        """
        if not self.blob_service_client:
            raise ValueError("Blob service client not initialized")

        try:
            thumbnails = ImageProcessor.generate_thumbnails(image_data)
            thumbnail_urls = {}

            for size_name, thumbnail_data in thumbnails.items():
                blob_name = f"{image_id}_{size_name}.webp"

                blob_client = self.blob_service_client.get_blob_client(
                    container=self.thumbnails_container, blob=blob_name
                )

                content_settings = ContentSettings(content_type="image/webp")
                await blob_client.upload_blob(
                    thumbnail_data, overwrite=True, content_settings=content_settings
                )

                thumbnail_urls[size_name] = blob_name

            logger.info(f"Thumbnails generated and uploaded for image: {image_id}")
            return thumbnail_urls
        except Exception as e:
            logger.error(f"Failed to generate thumbnails: {str(e)}", exc_info=True)
            raise Exception(f"Failed to generate thumbnails: {str(e)}")

    def generate_sas_url(self, blob_name: str, container: str, expiry_hours: int = 1):
        """Generate SAS URL for a blob"""
        return SASTokenGenerator.generate_sas_url(blob_name, container, expiry_hours)

    async def delete_blob(self, blob_name: str, container: str) -> bool:
        """Delete a blob from storage"""
        if not self.blob_service_client:
            raise ValueError("Blob service client not initialized")

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=container, blob=blob_name
            )
            await blob_client.delete_blob()
            logger.info(f"Blob deleted: {blob_name} from {container}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete blob {blob_name}: {str(e)}", exc_info=True)
            raise Exception(f"Failed to delete blob: {str(e)}")

    async def close(self):
        """Close Azure Blob Storage client to prevent resource leaks"""
        try:
            if self.blob_service_client:
                await self.blob_service_client.close()
                logger.info("Blob service client closed")
        except Exception as e:
            logger.error(f"Error closing Azure Storage client: {str(e)}", exc_info=True)

    async def __aenter__(self):
        """Context manager entry"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup resources"""
        await self.close()
