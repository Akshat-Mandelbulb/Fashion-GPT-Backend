from flask import Flask, request, jsonify, send_from_directory, g
from flask_cors import CORS
from config import settings
from models.schemas import (
    FashionQueryRequest,
    FashionQueryResponse,
    ImageUploadResponse,
    HealthResponse,
    BulkUploadResponse,
    BulkImageUploadResult,
    ConversationCreate,
    ConversationResponse,
    ChatRequest,
    ChatResponse,
    MessageResponse,
    ConversationImagesUploadResponse
)
from services.azure_storage import AzureStorageService
from services.azure_vision import AzureVisionService
from services.azure_search import AzureSearchService
from services.azure_openai import AzureOpenAIService
from services.fashion_gpt import FashionGPTService
from services.conversation_service import ConversationService
from database import get_db, init_db, close_db
from datetime import datetime, timezone
import logging
import os
import asyncio
import json

# Setup Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask
app = Flask(__name__)
CORS(app)  # Enable CORS

# Database Teardown Context
app.teardown_appcontext(close_db)

# Initialize DB
with app.app_context():
    init_db()
    logger.info("Database initialized")

# Azure Configuration Check
def check_azure_config():
    required_vars = [
        'AZURE_OPENAI_ENDPOINT', 'AZURE_OPENAI_KEY',
        'AZURE_STORAGE_CONNECTION_STRING', 'AZURE_STORAGE_ACCOUNT_NAME', 'AZURE_STORAGE_ACCOUNT_KEY',
        'AZURE_SEARCH_ENDPOINT', 'AZURE_SEARCH_ADMIN_KEY'
    ]
    missing = [var for var in required_vars if not getattr(settings, var, None)]
    return len(missing) == 0, missing

azure_configured, missing_vars = check_azure_config()

# Initialize Services
if azure_configured:
    try:
        storage_service = AzureStorageService()
        vision_service = AzureVisionService()
        search_service = AzureSearchService() # Global Service
        openai_service = AzureOpenAIService()
        fashion_gpt_service = FashionGPTService()
        conversation_service = ConversationService()
        logger.info("✅ All Azure services initialized successfully")
    except Exception as e:
        logger.error(f"❌ Error initializing Azure services: {str(e)}")
        azure_configured = False
else:
    logger.warning(f"⚠️  Azure services not configured. Missing: {', '.join(missing_vars)}")

# Static Files Setup
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")

# --- Routes ---

@app.route("/api/images/upload", methods=["POST"])
async def upload_image():
    if not azure_configured:
        return jsonify({"detail": "Azure services not configured"}), 503

    try:
        if 'file' not in request.files:
            return jsonify({"detail": "No file part"}), 400
        
        file = request.files['file']
        designer_id = request.form.get("designer_id", "demo-designer")

        if file.filename == '':
            return jsonify({"detail": "No selected file"}), 400

        if not file.content_type.startswith('image/'):
            return jsonify({"detail": "File must be an image"}), 400

        file_data = file.read() # Read bytes in Flask
        
        if len(file_data) > 10 * 1024 * 1024:
            return jsonify({"detail": "Image must be less than 10MB"}), 400

        # Upload to Azure
        image_id, blob_name = storage_service.upload_image(file_data, file.filename)
        thumbnail_blobs = storage_service.generate_and_upload_thumbnails(file_data, image_id)
        
        # Async Analysis
        sas_url = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=2)
        analysis = await vision_service.analyze_fashion_image_async(sas_url)
        metadata = vision_service.extract_fashion_metadata(analysis, file.filename)

        # Prepare Search Document
        colors_str = ', '.join(analysis['colors']) if analysis['colors'] else 'unknown'
        tags_str = ', '.join(analysis['tags']) if analysis['tags'] else ''
        detailed_description = f"{analysis['description']}. Tags: {tags_str}. Colors: {colors_str}"
        original_url = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=24)

        search_document = {
            "image_id": image_id,
            "image_url": original_url,
            "description": analysis['description'],
            "detailed_description": detailed_description,
            "item_type": metadata['item_type'],
            "category": metadata['category'],
            "colors": colors_str,
            "style": metadata['style'],
            "season": metadata['season'],
            "occasion": metadata['occasion'],
            "material": metadata['material'],
            "brand": metadata['brand'],
            "tags": tags_str,
            "designer_id": designer_id,
            "upload_timestamp": datetime.now(timezone.utc).isoformat(),
            "filename": file.filename,
            "original_blob": blob_name,
            "thumbnail_small": thumbnail_blobs['small'],
            "thumbnail_medium": thumbnail_blobs['medium'],
            "thumbnail_large": thumbnail_blobs['large']
        }

        search_service.index_document(search_document)

        thumbnail_urls = {
            size: storage_service.generate_sas_url(blob, 'thumbnails', expiry_hours=24)
            for size, blob in thumbnail_blobs.items()
        }

        response = ImageUploadResponse(
            image_id=image_id,
            original_url=original_url,
            thumbnail_urls=thumbnail_urls,
            analysis=analysis,
            message="Image uploaded and processed successfully"
        )
        return jsonify(response.model_dump())

    except Exception as e:
        logger.error(f"Error uploading image: {str(e)}")
        return jsonify({"detail": str(e)}), 500

@app.route("/api/images/bulk-upload", methods=["POST"])
async def bulk_upload_images():
    if not azure_configured:
        return jsonify({"detail": "Azure services not configured"}), 503
    
    files = request.files.getlist("files")
    designer_id = request.form.get("designer_id", "demo-designer")
    
    if not files:
        return jsonify({"detail": "No files provided"}), 400

    async def process_single_image(file_storage):
        try:
            filename = file_storage.filename
            if not file_storage.content_type.startswith('image/'):
                return BulkImageUploadResult(filename=filename, status="failed", message="Not an image")
            
            file_data = file_storage.read()
            if len(file_data) > 10 * 1024 * 1024:
                return BulkImageUploadResult(filename=filename, status="failed", message="Image > 10MB")
            
            # Logic same as single upload
            image_id, blob_name = storage_service.upload_image(file_data, filename)
            thumbnail_blobs = storage_service.generate_and_upload_thumbnails(file_data, image_id)
            sas_url = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=2)
            
            analysis = await vision_service.analyze_fashion_image_async(sas_url)
            metadata = vision_service.extract_fashion_metadata(analysis, filename)
            
            colors_str = ', '.join(analysis['colors']) if analysis['colors'] else 'unknown'
            tags_str = ', '.join(analysis['tags']) if analysis['tags'] else ''
            original_url = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=24)
            
            search_document = {
                "image_id": image_id,
                "image_url": original_url,
                "description": analysis['description'],
                "detailed_description": analysis.get('detailed_description', analysis['description']),
                "item_type": metadata['item_type'],
                "category": metadata['category'],
                "colors": colors_str,
                "style": metadata['style'],
                "season": metadata['season'],
                "occasion": metadata['occasion'],
                "material": metadata['material'],
                "brand": metadata['brand'],
                "tags": tags_str,
                "designer_id": designer_id,
                "upload_timestamp": datetime.now(timezone.utc).isoformat(),
                "filename": filename,
                "original_blob": blob_name,
                "thumbnail_small": thumbnail_blobs['small'],
                "thumbnail_medium": thumbnail_blobs['medium'],
                "thumbnail_large": thumbnail_blobs['large']
            }
            
            search_service.index_document(search_document)
            
            thumbnail_url = storage_service.generate_sas_url(thumbnail_blobs['medium'], 'thumbnails', expiry_hours=24)
            
            return BulkImageUploadResult(
                filename=filename, image_id=image_id, status="success",
                message="Uploaded successfully", thumbnail_url=thumbnail_url
            )
        except Exception as e:
            return BulkImageUploadResult(filename=file_storage.filename, status="failed", message=str(e))

    # Run Async Tasks
    tasks = [process_single_image(f) for f in files]
    results = await asyncio.gather(*tasks)
    
    successful = sum(1 for r in results if r.status == "success")
    failed = sum(1 for r in results if r.status != "success")
    
    response = BulkUploadResponse(
        total=len(files), successful=successful, failed=failed,
        results=results, message=f"Processed {len(files)} images"
    )
    return jsonify(response.model_dump())

@app.route("/api/fashion/query", methods=["POST"])
async def fashion_query():
    if not azure_configured:
        return jsonify({"detail": "Azure services not configured"}), 503
    
    try:
        data = request.get_json()
        req_model = FashionQueryRequest(**data)
        
        result = fashion_gpt_service.query(req_model.query, req_model.designer_id)
        
        response = FashionQueryResponse(
            answer=result['answer'],
            images=result['images'],
            tokens_used=result.get('tokens_used', 0),
            query_type=result.get('query_type', 'text')
        )
        return jsonify(response.model_dump())
    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        return jsonify({"detail": str(e)}), 500

@app.route("/api/images/<image_id>", methods=["DELETE"])
async def delete_image(image_id):
    if not azure_configured:
        return jsonify({"detail": "Azure services not configured"}), 503
    
    try:
        search_service.delete_document(image_id)
        storage_service.delete_blob(f"{image_id}.jpg", "images")
        for size in ["small", "medium", "large"]:
            storage_service.delete_blob(f"{image_id}_{size}.jpg", "thumbnails")
        
        return jsonify({"message": "Image deleted successfully", "image_id": image_id})
    except Exception as e:
        return jsonify({"detail": str(e)}), 500

@app.route("/api/health", methods=["GET"])
def health_check():
    if azure_configured:
        resp = HealthResponse(
            status="healthy", version="1.0.0",
            services={"storage": "connected", "vision": "connected", "search": "connected", "openai": "connected"}
        )
    else:
        resp = HealthResponse(
            status="not_configured", version="1.0.0",
            services={"message": f"Missing: {', '.join(missing_vars)}"}
        )
    return jsonify(resp.model_dump())

@app.route("/api/conversations", methods=["POST"])
def create_conversation():
    if not azure_configured:
        return jsonify({"detail": "Azure not configured"}), 503
    
    try:
        data = request.get_json() or {}
        # Manually validate Pydantic model
        req_model = ConversationCreate(**data)
        
        db = get_db()
        conversation = conversation_service.create_conversation(
            db, title=req_model.title, designer_id=req_model.designer_id
        )
        
        # Calculate counts
        msg_count = len(conversation_service.get_messages(db, conversation.id))
        img_count = len(conversation_service.get_conversation_images(db, conversation.id))
        
        resp = ConversationResponse(
            id=conversation.id, title=conversation.title,
            azure_index_name=conversation.azure_index_name,
            designer_id=conversation.designer_id,
            created_at=conversation.created_at, updated_at=conversation.updated_at,
            message_count=msg_count, image_count=img_count
        )
        return jsonify(resp.model_dump())
    except Exception as e:
        logger.error(f"Error: {e}")
        return jsonify({"detail": str(e)}), 500

@app.route("/api/conversations", methods=["GET"])
def list_conversations():
    if not azure_configured: return jsonify({"detail": "Azure not configured"}), 503
    
    designer_id = request.args.get("designer_id")
    db = get_db()
    
    try:
        conversations = conversation_service.list_conversations(db, designer_id)
        result = []
        for conv in conversations:
            msg_count = len(conversation_service.get_messages(db, conv.id))
            img_count = len(conversation_service.get_conversation_images(db, conv.id))
            result.append(ConversationResponse(
                id=conv.id, title=conv.title, azure_index_name=conv.azure_index_name,
                designer_id=conv.designer_id, created_at=conv.created_at,
                updated_at=conv.updated_at, message_count=msg_count, image_count=img_count
            ).model_dump())
        
        return jsonify(result)
    except Exception as e:
        return jsonify({"detail": str(e)}), 500

@app.route("/api/conversations/<conversation_id>", methods=["GET"])
def get_conversation(conversation_id):
    if not azure_configured: return jsonify({"detail": "Azure not configured"}), 503
    
    db = get_db()
    conversation = conversation_service.get_conversation(db, conversation_id)
    if not conversation:
        return jsonify({"detail": "Conversation not found"}), 404
    
    msg_count = len(conversation_service.get_messages(db, conversation.id))
    img_count = len(conversation_service.get_conversation_images(db, conversation.id))
    
    resp = ConversationResponse(
        id=conversation.id, title=conversation.title,
        azure_index_name=conversation.azure_index_name,
        designer_id=conversation.designer_id,
        created_at=conversation.created_at, updated_at=conversation.updated_at,
        message_count=msg_count, image_count=img_count
    )
    return jsonify(resp.model_dump())

@app.route("/api/conversations/<conversation_id>", methods=["DELETE"])
def delete_conversation(conversation_id):
    if not azure_configured: return jsonify({"detail": "Azure not configured"}), 503
    
    db = get_db()
    success = conversation_service.delete_conversation(db, conversation_id)
    if not success:
        return jsonify({"detail": "Conversation not found"}), 404
    
    return jsonify({"message": "Conversation deleted successfully"})

@app.route("/api/conversations/<conversation_id>/messages", methods=["GET"])
def get_conversation_messages(conversation_id):
    if not azure_configured: return jsonify({"detail": "Azure not configured"}), 503
    
    db = get_db()
    conversation = conversation_service.get_conversation(db, conversation_id)
    if not conversation:
        return jsonify({"detail": "Conversation not found"}), 404
    
    messages = conversation_service.get_messages(db, conversation_id)
    return jsonify([MessageResponse.from_orm(msg).model_dump() for msg in messages])

@app.route("/api/conversations/<conversation_id>/images", methods=["POST"])
async def upload_conversation_images(conversation_id):
    if not azure_configured: return jsonify({"detail": "Azure not configured"}), 503
    
    db = get_db()
    conversation = conversation_service.get_conversation(db, conversation_id)
    if not conversation:
        return jsonify({"detail": "Conversation not found"}), 404
    
    files = request.files.getlist("files")
    conv_search_service = AzureSearchService(index_name=conversation.azure_index_name)
    
    async def process_image(file_storage):
        try:
            filename = file_storage.filename
            if not file_storage.content_type.startswith('image/'):
                return BulkImageUploadResult(filename=filename, status="failed", message="Not an image")
            
            file_data = file_storage.read()
            # ... Upload & Analyze Logic similar to generic upload ...
            image_id, blob_name = storage_service.upload_image(file_data, filename)
            thumbnail_blobs = storage_service.generate_and_upload_thumbnails(file_data, image_id)
            sas_url = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=2)
            
            analysis = await vision_service.analyze_fashion_image_async(sas_url)
            metadata = vision_service.extract_fashion_metadata(analysis, filename)
            
            colors_str = ', '.join(analysis['colors']) if analysis['colors'] else 'unknown'
            tags_str = ', '.join(analysis['tags']) if analysis['tags'] else ''
            original_url = storage_service.generate_sas_url(blob_name, 'images', expiry_hours=24)
            
            search_document = {
                "image_id": image_id,
                "image_url": original_url,
                "description": analysis['description'],
                "detailed_description": f"{analysis['description']}. Tags: {tags_str}. Colors: {colors_str}",
                "item_type": metadata['item_type'],
                "category": metadata['category'],
                "colors": colors_str,
                "style": metadata['style'],
                "season": metadata['season'],
                "occasion": metadata['occasion'],
                "material": metadata['material'],
                "brand": metadata['brand'],
                "tags": tags_str,
                "designer_id": conversation.designer_id,
                "upload_timestamp": datetime.now(timezone.utc).isoformat(),
                "filename": filename,
                "original_blob": blob_name,
                "thumbnail_small": thumbnail_blobs['small'],
                "thumbnail_medium": thumbnail_blobs['medium'],
                "thumbnail_large": thumbnail_blobs['large']
            }
            
            conv_search_service.index_document(search_document)
            
            thumbnail_urls = {
                size: storage_service.generate_sas_url(blob, 'thumbnails', expiry_hours=24)
                for size, blob in thumbnail_blobs.items()
            }
            
            # Save to SQLite
            conversation_service.add_conversation_image(db, conversation_id, {
                'image_id': image_id,
                'filename': filename,
                'original_url': original_url,
                'thumbnail_small_url': thumbnail_urls['small'],
                'thumbnail_medium_url': thumbnail_urls['medium'],
                'thumbnail_large_url': thumbnail_urls['large'],
                'description': analysis['description'],
                'tags': tags_str,
                'colors': colors_str
            })
            
            return BulkImageUploadResult(
                filename=filename, image_id=image_id, status="success",
                message="Uploaded successfully", thumbnail_url=thumbnail_urls['medium']
            )
        except Exception as e:
            return BulkImageUploadResult(filename=file_storage.filename, status="failed", message=str(e))

    tasks = [process_image(f) for f in files]
    results = await asyncio.gather(*tasks)
    
    successful = sum(1 for r in results if r.status == "success")
    failed = sum(1 for r in results if r.status != "success")
    
    resp = ConversationImagesUploadResponse(
        conversation_id=conversation_id, total=len(files), successful=successful,
        failed=failed, results=results,
        message=f"Processed {len(files)} images"
    )
    return jsonify(resp.model_dump())

@app.route("/api/conversations/<conversation_id>/chat", methods=["POST"])
def chat_with_conversation(conversation_id):
    if not azure_configured: return jsonify({"detail": "Azure not configured"}), 503
    
    db = get_db()
    conversation = conversation_service.get_conversation(db, conversation_id)
    if not conversation:
        return jsonify({"detail": "Conversation not found"}), 404
        
    try:
        data = request.get_json()
        req_model = ChatRequest(**data)
        
        from services.multi_agent_service import MultiAgentOrchestrator
        
        conversation_service.add_message(db, conversation_id, "user", req_model.query, 0)
        
        orchestrator = MultiAgentOrchestrator(conversation_index_name=conversation.azure_index_name)
        
        previous_messages = conversation_service.get_messages(db, conversation_id)
        conversation_history = [
            {"role": msg.role, "content": msg.content}
            for msg in previous_messages[-10:]
        ]
        
        response = orchestrator.process_query(req_model.query, conversation_history)
        
        assistant_message = conversation_service.add_message(
            db, conversation_id, "assistant", response['answer'], len(response.get('images', []))
        )
        
        chat_response = ChatResponse(
            conversation_id=conversation_id,
            message_id=assistant_message.id,
            answer=response['answer'],
            images=response.get('images', []),
            tokens_used=response.get('tokens_used', 0)
        )
        return jsonify(chat_response.model_dump())
        
    except Exception as e:
        logger.error(f"Error processing chat: {e}")
        return jsonify({"detail": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(settings.PORT), debug=True)