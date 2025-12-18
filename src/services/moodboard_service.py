import logging
import uuid
from typing import Dict, List, Optional

from database import get_db
from models.image_model import Image
from models.moodboard_model import Moodboard, MoodboardImage
from services.azure_search_service import AzureSearchService
from services.collections_service import get_collection_images
from services.conversation_service import get_conversation_by_id
from services.images_service import ImagesService
from utils.constants import ErrorMessages
from utils.decorators import time_execution
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


class MoodboardService:
    def __init__(self):
        self.search_service = AzureSearchService()

    def _generate_aesthetic_summary(
        self, color_palette: Dict, style_summary: Dict
    ) -> str:
        """Generate a text summary of the aesthetic direction"""
        summary_parts: List[str] = []

        if color_palette.get("dominant_colors"):
            colors = ", ".join(color_palette["dominant_colors"][:3])
            summary_parts.append(f"Color Palette: {colors}")

        if color_palette.get("primary_colors"):
            primary = ", ".join(color_palette["primary_colors"][:2])
            summary_parts.append(f"Primary Colors: {primary}")

        if style_summary.get("dominant_styles"):
            styles = ", ".join([s[0] for s in style_summary["dominant_styles"][:2]])
            summary_parts.append(f"Style Direction: {styles}")

        if style_summary.get("fabrics"):
            fabrics = ", ".join([f[0] for f in style_summary["fabrics"][:3]])
            summary_parts.append(f"Materials: {fabrics}")

        if style_summary.get("patterns"):
            patterns = ", ".join([p[0] for p in style_summary["patterns"][:2]])
            summary_parts.append(f"Patterns: {patterns}")

        if style_summary.get("occasions"):
            occasions = ", ".join([o[0] for o in style_summary["occasions"][:2]])
            summary_parts.append(f"Occasions: {occasions}")

        return " | ".join(summary_parts) if summary_parts else "Fashion collection"

    def _generate_layout(self, num_images: int) -> Dict:
        """Generate a grid layout for moodboard images"""
        positions: List[Dict[str, int]] = []

        if num_images <= 4:
            cols, rows = 2, 2
            size = 300
        elif num_images <= 6:
            cols, rows = 3, 2
            size = 250
        elif num_images <= 9:
            cols, rows = 3, 3
            size = 220
        else:
            cols, rows = 4, 3
            size = 200

        gap = 10
        total_width = cols * (size + gap) - gap
        total_height = rows * (size + gap) - gap

        for i in range(min(num_images, 12)):
            row = i // cols
            col = i % cols
            positions.append(
                {"x": col * (size + gap), "y": row * (size + gap), "w": size, "h": size}
            )

        return {"width": total_width, "height": total_height, "positions": positions}

    async def _get_images_for_source(
        self, conversation_id: Optional[str] = None, collection_id: Optional[str] = None
    ) -> List[Image]:
        """Helper to get images from either conversation or collection"""
        if conversation_id:
            # Reusing conversation service logic but we need access to the function.
            # Assuming get_conversation_by_id checks existence
            await get_conversation_by_id(conversation_id)

            # We need to implement or import a way to get images without pagination or with large limit
            # Since get_conversation_images is paginated, we might need a direct db call or max limit
            db = get_db()
            images_collection = db.get_collection("images")
            cursor = images_collection.find({"conversation_id": conversation_id}).limit(
                12
            )
            docs = await cursor.to_list(length=12)
            return [Image.from_document(doc) for doc in docs]

        elif collection_id:
            # Similar logic for collection
            images, _ = await get_collection_images(collection_id, limit=12, offset=0)
            return images
        return []

    @time_execution
    async def generate_moodboard(
        self,
        conversation_id: Optional[str] = None,
        collection_id: Optional[str] = None,
        name: str = "Moodboard",
    ) -> tuple[Moodboard, List[Image]]:
        """Generate a moodboard from images in a conversation or collection"""
        if not conversation_id and not collection_id:
            raise ValueError("Must provide conversation_id or collection_id")

        # 1. Gather Data
        images = await self._get_images_for_source(conversation_id, collection_id)

        if not images:
            # Create empty moodboard if no images
            # Or raise error? Let's proceed with empty one but logging warning
            logger.warning(
                f"No images found for moodboard source: {conversation_id or collection_id}"
            )

        # 2. Get Analytics from Search Service
        # Note: These operations satisfy "CPU bound" part of async if they were heavy,
        # but here they make network calls to Azure Search.
        # Ideally we run them in parallel if possible, but Azure SDK is sync.
        # We can wrap in run_in_executor if needed for high load, but keeping simple for now.

        color_palette = self.search_service.get_color_palette(
            conversation_id=conversation_id, collection_id=collection_id
        )
        style_summary = self.search_service.get_style_summary(
            conversation_id=conversation_id, collection_id=collection_id
        )

        # 3. Process Logic
        aesthetic_summary = self._generate_aesthetic_summary(
            color_palette, style_summary
        )
        layout = self._generate_layout(len(images))

        # 4. Create Model
        moodboard = Moodboard(
            moodboard_id=uuid.uuid4(),
            name=name,
            conversation_id=conversation_id,
            collection_id=collection_id,
            palette_json=color_palette,
            style_summary_json=style_summary,
            layout_json=layout,
            aesthetic_summary=aesthetic_summary,
        )

        # 5. Add Images
        images_list = moodboard.images
        for idx, image in enumerate(images[:12]):
            pos = (
                layout["positions"][idx]
                if idx < len(layout["positions"])
                else {"x": 0, "y": 0, "w": 200, "h": 200}
            )
            mb_image = MoodboardImage(
                image_id=image.image_id,
                position_x=pos["x"],
                position_y=pos["y"],
                width=pos["w"],
                height=pos["h"],
            )
            images_list.append(mb_image)

        # 6. Save to DB
        db = get_db()
        moodboards_collection = db.get_collection("moodboards")
        await moodboards_collection.insert_one(moodboard.model_to_dict())

        logger.info(
            f"Generated moodboard {moodboard.get_id()} with {len(images)} images"
        )
        return moodboard, images

    @time_execution
    async def get_moodboard(self, moodboard_id: str) -> tuple[Moodboard, List[Image]]:
        db = get_db()
        moodboards_collection = db.get_collection("moodboards")
        doc = await moodboards_collection.find_one({"moodboard_id": moodboard_id})

        if not doc:
            raise ResourceNotFoundError(
                ErrorMessages.RESOURCE_NOT_FOUND.format(id=moodboard_id)
            )

        moodboard = Moodboard.from_document(doc)
        image_ids = [img.image_id for img in moodboard.images]

        image_service = ImagesService()
        images = await image_service.get_images_by_ids(image_ids)

        return moodboard, images

    @time_execution
    async def delete_moodboard(self, moodboard_id: str) -> bool:
        db = get_db()
        moodboards_collection = db.get_collection("moodboards")
        result = await moodboards_collection.delete_one({"moodboard_id": moodboard_id})

        if result.deleted_count == 0:
            raise ResourceNotFoundError(
                ErrorMessages.RESOURCE_NOT_FOUND.format(id=moodboard_id)
            )

        return True
