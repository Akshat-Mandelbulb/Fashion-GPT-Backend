from azure.storage.blob import BlobServiceClient, ContentSettings
from config import settings
from utils.image_processing import ImageProcessor
from utils.sas_tokens import SASTokenGenerator
from typing import Dict, Tuple
import uuid
import logging

logger = logging.getLogger(__name__)


class AzureStorageService:
    """Handle all Azure Blob Storage operations"""
    
    def __init__(self):
        self.blob_service_client = BlobServiceClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING
        )
        self.images_container = "images"
        self.thumbnails_container = "thumbnails"
        self._ensure_containers_exist()
    
    def _ensure_containers_exist(self):
        """Create containers if they don't exist (lazy creation)"""
        try:
            for container_name in [self.images_container, self.thumbnails_container]:
                try:
                    container_client = self.blob_service_client.get_container_client(container_name)
                    container_client.create_container()
                    logger.info(f"Created container: {container_name}")
                except Exception as e:
                    if "ContainerAlreadyExists" in str(e) or "already exists" in str(e).lower():
                        logger.info(f"Container already exists: {container_name}")
                    else:
                        raise e
        except Exception as e:
            logger.error(f"Error ensuring containers exist: {str(e)}")
            raise
    
    def upload_image(self, file_data: bytes, filename: str) -> Tuple[str, str]:
        """
        Upload original image to blob storage
        
        Args:
            file_data: Image data as bytes
            filename: Original filename
            
        Returns:
            Tuple of (image_id, blob_name)
        """
        try:
            image_id = str(uuid.uuid4())
            extension = filename.split('.')[-1] if '.' in filename else 'jpg'
            blob_name = f"{image_id}.{extension}"
            
            optimized_data = ImageProcessor.optimize_image(file_data)
            
            blob_client = self.blob_service_client.get_blob_client(
                container=self.images_container,
                blob=blob_name
            )
            
            content_settings = ContentSettings(content_type='image/jpeg')
            blob_client.upload_blob(
                optimized_data,
                overwrite=True,
                content_settings=content_settings
            )
            
            logger.info(f"Uploaded image: {blob_name}")
            return image_id, blob_name
            
        except Exception as e:
            logger.error(f"Error uploading image: {str(e)}")
            raise Exception(f"Failed to upload image: {str(e)}")
    
    def generate_and_upload_thumbnails(self, image_data: bytes, image_id: str) -> Dict[str, str]:
        """
        Generate and upload thumbnails for an image
        
        Args:
            image_data: Original image data
            image_id: Unique image identifier
            
        Returns:
            Dictionary with thumbnail URLs (small, medium, large)
        """
        try:
            thumbnails = ImageProcessor.generate_thumbnails(image_data)
            thumbnail_urls = {}
            
            for size_name, thumbnail_data in thumbnails.items():
                blob_name = f"{image_id}_{size_name}.jpg"
                
                blob_client = self.blob_service_client.get_blob_client(
                    container=self.thumbnails_container,
                    blob=blob_name
                )
                
                content_settings = ContentSettings(content_type='image/jpeg')
                blob_client.upload_blob(
                    thumbnail_data,
                    overwrite=True,
                    content_settings=content_settings
                )
                
                thumbnail_urls[size_name] = blob_name
                logger.info(f"Uploaded thumbnail: {blob_name}")
            
            return thumbnail_urls
            
        except Exception as e:
            logger.error(f"Error generating thumbnails: {str(e)}")
            raise Exception(f"Failed to generate thumbnails: {str(e)}")
    
    def generate_sas_url(self, blob_name: str, container: str, expiry_hours: int = 1) -> str:
        """Generate SAS URL for a blob"""
        return SASTokenGenerator.generate_sas_url(blob_name, container, expiry_hours)
    
    def delete_blob(self, blob_name: str, container: str) -> bool:
        """Delete a blob from storage"""
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=container,
                blob=blob_name
            )
            blob_client.delete_blob()
            logger.info(f"Deleted blob: {blob_name} from {container}")
            return True
        except Exception as e:
            logger.error(f"Error deleting blob: {str(e)}")
            return False