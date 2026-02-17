import asyncio
import logging
from typing import List, Optional, Tuple

from modules.chat.services.conversation_service import get_conversation_title
from modules.collections.services.collections_service import get_collection_name
from modules.images.models.image_model import Image, ImageSourceType
from modules.images.services.images_service import ImagesService
from modules.moodboard.models.moodboard_model import (
    ColorPalette,
    Moodboard,
    MoodboardReferenceType,
    MoodboardRequest,
    Styles,
)
from shared.services.azure_search_service import AzureSearchService
from shared.utils.datetime import utc_now
from shared.utils.decorators import time_execution
from shared.utils.exceptions import ResourceNotFoundError
from shared.utils.helpers import create_cryptographic_hash_of_string
from shared.utils.mongo_utils import Mongo, MongoCollections

logger = logging.getLogger(__name__)


def generate_aesthetic_summary(
    color_palette: ColorPalette, style_summary: Styles
) -> str:
    """Generate a text summary of the aesthetic direction"""
    summary_parts: List[str] = []

    if color_palette.dominant_colors:
        colors = ", ".join(color_palette.dominant_colors[:3])
        summary_parts.append(f"Color Palette: {colors}")

    if color_palette.primary_colors:
        primary = ", ".join(color_palette.primary_colors[:2])
        summary_parts.append(f"Primary Colors: {primary}")

    if style_summary.dominant_styles:
        styles = ", ".join([s for s in style_summary.dominant_styles[:2]])
        summary_parts.append(f"Style Direction: {styles}")

    if style_summary.fabrics:
        fabrics = ", ".join([f for f in style_summary.fabrics[:3]])
        summary_parts.append(f"Materials: {fabrics}")

    if style_summary.patterns:
        patterns = ", ".join([p for p in style_summary.patterns[:2]])
        summary_parts.append(f"Patterns: {patterns}")

    if style_summary.occasions:
        occasions = ", ".join([o for o in style_summary.occasions[:2]])
        summary_parts.append(f"Occasions: {occasions}")

    return " | ".join(summary_parts) if summary_parts else "Fashion collection"


@time_execution
async def get_moodboard_name(request: MoodboardRequest) -> str:
    title: Optional[str] = None
    if request.referenceType == MoodboardReferenceType.COLLECTION:
        title = await get_collection_name(request.referenceId)
    elif request.referenceType == MoodboardReferenceType.CONVERSATION:
        title = await get_conversation_title(request.referenceId)

    if not title:
        return "Moodboard"

    return title + " Moodboard"


@time_execution
async def generate_moodboard(
    request: MoodboardRequest,
) -> Tuple[Moodboard, List[Image]]:
    match request.referenceType:
        case MoodboardReferenceType.COLLECTION:
            image_source_type = ImageSourceType.COLLECTION
        case MoodboardReferenceType.CONVERSATION:
            image_source_type = ImageSourceType.CONVERSATION
        case _:
            image_source_type = ImageSourceType.MOODBOARD

    logger.info("Fetching images from source")
    images_task = asyncio.create_task(
        ImagesService.get_images_from_source(request.referenceId, image_source_type)
    )

    async def fetch_moodboard():
        return await Mongo.find_one(
            collection_name=MongoCollections.MOODBOARD,
            filters={
                "reference_id": request.referenceId,
                "reference_type": request.referenceType.value,
            },
        )

    logger.info("Fetching moodboard from database")
    moodboard_task = asyncio.create_task(fetch_moodboard())

    logger.info("Gathering results")
    images, moodboard_document = await asyncio.gather(images_task, moodboard_task)

    # Sort images to ensure deterministic hash
    images.sort(key=lambda x: x.image_id)

    image_id_string = "".join([img.image_id.replace("-", "") for img in images])
    moodboard_hash = create_cryptographic_hash_of_string(image_id_string)

    if moodboard_document:
        moodboard = Moodboard.from_document(moodboard_document)

        if moodboard.hash == moodboard_hash:
            logger.info("Moodboard already exists")
            return moodboard, images

    search_service = await AzureSearchService.create()

    color_palette, styles, name = await asyncio.gather(
        search_service.get_color_palette(request),
        search_service.get_style_summary(request),
        get_moodboard_name(request),
    )

    # asthetic_summary = generate_aesthetic_summary(color_palette, styles)

    if moodboard_document:
        moodboard = Moodboard.from_document(moodboard_document)

        moodboard.hash = moodboard_hash
        moodboard.color_palette = color_palette
        moodboard.styles = styles
        moodboard.aesthetics = ""
        moodboard.hash = moodboard_hash
        moodboard.updated_at = utc_now()

        logger.info("Updating moodboard")

        await Mongo.update_one(
            collection_name=MongoCollections.MOODBOARD,
            filters={"moodboard_id": moodboard.get_id()},
            update={"$set": moodboard.model_to_dict()},
        )

        return moodboard, images

    moodboard = Moodboard(
        name=name,
        reference_id=request.referenceId,
        reference_type=request.referenceType,
        color_palette=color_palette,
        styles=styles,
        aesthetics="",
        hash=moodboard_hash,
    )

    await Mongo.insert_one(
        collection_name=MongoCollections.MOODBOARD,
        document=moodboard.model_to_dict(),
    )

    return moodboard, images


@time_execution
async def get_moodboard_by_id(moodboard_id: str) -> Moodboard:
    moodboard_document = await Mongo.find_one(
        collection_name=MongoCollections.MOODBOARD,
        filters={"moodboard_id": moodboard_id},
    )

    if not moodboard_document:
        raise ResourceNotFoundError(f"Moodboard was not found with id: {moodboard_id}")

    return Moodboard.from_document(moodboard_document)
