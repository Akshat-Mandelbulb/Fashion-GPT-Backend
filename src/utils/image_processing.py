import hashlib
import logging
from io import BytesIO
from typing import Dict, Tuple

from PIL import Image

from models.image_model import ImageProperties
from utils.constants import ThumbnailSizes

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Handle image processing operations like resizing and thumbnail generation"""

    THUMBNAIL_SIZES = {
        ThumbnailSizes.SMALL: (200, 200),
        ThumbnailSizes.MEDIUM: (400, 400),
        ThumbnailSizes.LARGE: (800, 800),
    }

    @staticmethod
    def generate_thumbnails(image_data: bytes) -> Dict[str, bytes]:
        """
        Generate thumbnails in multiple sizes from image data

        Args:
            image_data: Original image as bytes

        Returns:
            Dictionary with size names as keys and thumbnail bytes as values
        """
        thumbnails = {}

        try:
            image: Image.Image = Image.open(BytesIO(image_data))

            if image.mode in ("RGBA", "LA", "P"):
                image = image.convert("RGB")

            for size_name, dimensions in ImageProcessor.THUMBNAIL_SIZES.items():
                thumbnail = image.copy()
                thumbnail.thumbnail(dimensions, Image.Resampling.LANCZOS)

                buffer = BytesIO()
                thumbnail.save(buffer, format="WEBP", quality=85, optimize=True)
                thumbnails[size_name] = buffer.getvalue()

            logger.info(f"Generated {len(thumbnails)} thumbnails.")
            return thumbnails

        except Exception as e:
            logger.error(f"Failed to generate thumbnails: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to generate thumbnails: {str(e)}")

    @staticmethod
    def optimize_image(image_data: bytes, max_size_mb: int = 2) -> bytes:
        """
        Optimize image to reduce file size while maintaining quality

        Args:
            image_data: Original image as bytes
            max_size_mb: Maximum file size in MB

        Returns:
            Optimized image as bytes
        """
        try:
            image: Image.Image = Image.open(BytesIO(image_data))

            if image.mode in ("RGBA", "LA", "P"):
                image = image.convert("RGB")

            buffer = BytesIO()
            quality = 90

            while quality > 50:
                buffer.seek(0)
                buffer.truncate()
                image.save(buffer, format="WEBP", quality=quality, optimize=True)

                if buffer.tell() <= max_size_mb * 1024 * 1024:
                    break

                quality -= 5

            logger.info(f"Optimized image. Final quality: {quality}")
            return buffer.getvalue()

        except Exception as e:
            logger.error(f"Failed to optimize image: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to optimize image: {str(e)}")

    @staticmethod
    def convert_to_webp(
        image_data: bytes, quality: int = 80
    ) -> Tuple[bytes, ImageProperties]:
        """
        Convert image to WebP format

        Args:
            image_data: Original image as bytes
            quality: WebP quality (0-100)

        Returns:
            WebP image as bytes
        """
        try:
            image: Image.Image = Image.open(BytesIO(image_data))

            # Convert to RGB if necessary (WebP doesn't support all modes directly like P with transparency sometimes issues, but mostly it handles RGBA)
            # However, for safety and consistency:
            if image.mode in ("P", "CMYK"):
                image = image.convert("RGB")

            buffer = BytesIO()
            image.save(buffer, format="WEBP", quality=quality, optimize=True)

            height = image.height
            width = image.width
            aspect_ratio = round(width / height, 2) if height else 0

            return buffer.getvalue(), ImageProperties(
                width=width, height=height, aspect_ratio=aspect_ratio
            )
        except Exception as e:
            logger.error(f"Failed to convert to WebP: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to convert to WebP: {str(e)}")

    @staticmethod
    def create_cryptographic_hash(image_bytes, algorithm="sha256") -> str | None:
        """
        Generates a hexadecimal cryptographic hash from image bytes.

        Args:
            image_bytes: The image data as a bytes object.
            algorithm: The hashing algorithm to use (e.g., 'md5', 'sha256', 'sha512').

        Returns:
            The hash as a hexadecimal string.
        """
        try:
            hash_func = hashlib.new(algorithm)
            hash_func.update(image_bytes)
            return hash_func.hexdigest()
        except ValueError:
            return None
