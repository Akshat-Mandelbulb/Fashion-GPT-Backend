import logging
from io import BytesIO
from typing import Dict, Optional

import requests
from PIL import Image

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Handle image processing operations like resizing and thumbnail generation"""

    THUMBNAIL_SIZES = {"small": (200, 200), "medium": (400, 400), "large": (800, 800)}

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
                thumbnail.save(buffer, format="JPEG", quality=85, optimize=True)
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
                image.save(buffer, format="JPEG", quality=quality, optimize=True)

                if buffer.tell() <= max_size_mb * 1024 * 1024:
                    break

                quality -= 5

            logger.info(f"Optimized image. Final quality: {quality}")
            return buffer.getvalue()

        except Exception as e:
            logger.error(f"Failed to optimize image: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to optimize image: {str(e)}")

    @staticmethod
    def get_aspect_ratio(source: str | bytes) -> Optional[float]:
        """
        Get the aspect ratio (width/height) of the image

        Args:
            source: Image source as string

        Returns:
            Optional[float]: Aspect ratio
        """
        try:
            if isinstance(source, str):
                if source.startswith(("http://", "https://")):
                    response = requests.get(source)
                    response.raise_for_status()
                    img = Image.open(BytesIO(response.content))
                else:
                    img = Image.open(source)
            else:
                img = Image.open(BytesIO(source))

            width, height = img.size

            if height == 0:
                return None

            return round(width / height, 2)
        except Exception as e:
            logger.error(f"Failed to get aspect ratio: {str(e)}", exc_info=True)
            return None

    @staticmethod
    def convert_to_webp(image_data: bytes, quality: int = 80) -> bytes:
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
            return buffer.getvalue()
        except Exception as e:
            logger.error(f"Failed to convert to WebP: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to convert to WebP: {str(e)}")
