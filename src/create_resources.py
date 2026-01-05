import asyncio
import sys
from pathlib import Path

from shared.services.azure_search_service import AzureSearchService
from shared.services.azure_storage_service import AzureStorageService
from shared.utils.logger_config import setup_logger

# Add src directory to Python path
src_path = Path(__file__).parent
sys.path.insert(0, str(src_path))


# Setup logger for this script
logger = setup_logger()


async def create_resources():
    """
    Initialize Azure services with resource creation enabled.
    This ensures indexes and containers exist before the main app starts.
    """
    logger.info("🚀 Starting resource creation script...")

    try:
        logger.info("📦 Ensuring Azure Search Index exists...")
        search_service = await AzureSearchService.create(ensure_indexes=True)
        logger.info("✅ Azure Search Index guaranteed.")

        logger.info("📦 Ensuring Azure Storage Containers exist...")
        storage_service = await AzureStorageService.create(ensure_containers=True)
        logger.info("✅ Azure Storage Containers guaranteed.")

        # We should close the services to be clean, though script exit clears them.
        await search_service.close()
        await storage_service.close()

        logger.info("🏁 Resource creation script completed successfully.")

    except Exception as e:
        logger.error(f"❌ Error creating resources: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(create_resources())
