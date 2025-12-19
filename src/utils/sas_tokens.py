import logging
from datetime import datetime, timedelta
from typing import Tuple

from azure.storage.blob import BlobSasPermissions, generate_blob_sas

from config import Config

logger = logging.getLogger(__name__)


class SASTokenGenerator:
    """Generate SAS tokens for secure blob access"""

    @staticmethod
    def generate_sas_url(
        blob_name: str, container_name: str, expiry_hours: int = 1
    ) -> Tuple[str, int]:
        """
        Generate a SAS URL for a blob with specified expiry time

        Args:
            blob_name: Name of the blob
            container_name: Name of the container
            expiry_hours: Hours until the SAS token expires (default: 1)

        Returns:
            Complete URL with SAS token
        """
        try:
            expiry = datetime.now() + timedelta(hours=expiry_hours)
            sas_token = generate_blob_sas(
                account_name=Config.AZURE_STORAGE_ACCOUNT_NAME,
                account_key=Config.AZURE_STORAGE_ACCOUNT_KEY,
                container_name=container_name,
                blob_name=blob_name,
                permission=BlobSasPermissions(read=True),
                expiry=expiry,
                cache_control="public, max-age=31536000",
            )

            blob_url = f"https://{Config.AZURE_STORAGE_ACCOUNT_NAME}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"
            logger.info(
                f"Generated SAS URL for blob: {blob_name} with expiry: {expiry}"
            )
            expiry_epoch = int(expiry.timestamp() * 1000)
            return blob_url, expiry_epoch

        except Exception as e:
            logger.error(f"Failed to generate SAS token: {str(e)}", exc_info=True)
            raise Exception(f"Failed to generate SAS token: {str(e)}")
