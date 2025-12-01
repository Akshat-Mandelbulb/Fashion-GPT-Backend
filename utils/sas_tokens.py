from datetime import datetime, timedelta
from azure.storage.blob import generate_blob_sas, BlobSasPermissions
from config import settings


class SASTokenGenerator:
    """Generate SAS tokens for secure blob access"""
    
    @staticmethod
    def generate_sas_url(blob_name: str, container_name: str, expiry_hours: int = 1) -> str:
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
            sas_token = generate_blob_sas(
                account_name=settings.AZURE_STORAGE_ACCOUNT_NAME,
                account_key=settings.AZURE_STORAGE_ACCOUNT_KEY,
                container_name=container_name,
                blob_name=blob_name,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.utcnow() + timedelta(hours=expiry_hours)
            )
            
            blob_url = f"https://{settings.AZURE_STORAGE_ACCOUNT_NAME}.blob.core.windows.net/{container_name}/{blob_name}?{sas_token}"
            return blob_url
            
        except Exception as e:
            raise Exception(f"Failed to generate SAS token: {str(e)}")