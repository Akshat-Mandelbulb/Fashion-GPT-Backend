from sqlalchemy.orm import Session
from models.database_models import Conversation, Message, ConversationImage
from services.azure_search import AzureSearchService
from datetime import datetime, timezone
from typing import List, Optional
import logging
import uuid

logger = logging.getLogger(__name__)


class ConversationService:
    """Handle conversation and message operations"""
    
    def __init__(self):
        self.search_service_manager = AzureSearchService()
    
    def create_conversation(self, db: Session, title: str = "New Chat", designer_id: str = "demo-designer") -> Conversation:
        """Create a new conversation with its own Azure Search index"""
        try:
            # Generate ID first so we can create the index before database insert
            conversation_id = str(uuid.uuid4())
            index_name = f"fashion-conv-{conversation_id}"
            
            logger.info(f"Creating conversation {conversation_id} with index {index_name}")
            
            # Create the Azure Search index first
            self.search_service_manager.create_index(index_name)
            
            # Now create the conversation object with all required fields
            conversation = Conversation(
                id=conversation_id,
                title=title,
                designer_id=designer_id,
                azure_index_name=index_name
            )
            
            db.add(conversation)
            db.commit()
            db.refresh(conversation)
            
            logger.info(f"✅ Created conversation {conversation.id} with dedicated index {index_name}")
            return conversation
            
        except Exception as e:
            db.rollback()
            logger.error(f"❌ Error creating conversation: {str(e)}")
            raise
    
    def get_conversation(self, db: Session, conversation_id: str) -> Optional[Conversation]:
        """Get a conversation by ID"""
        return db.query(Conversation).filter(Conversation.id == conversation_id).first()
    
    def list_conversations(self, db: Session, designer_id: str = None, limit: int = 50) -> List[Conversation]:
        """List all conversations"""
        query = db.query(Conversation)
        if designer_id:
            query = query.filter(Conversation.designer_id == designer_id)
        return query.order_by(Conversation.updated_at.desc()).limit(limit).all()
    
    def delete_conversation(self, db: Session, conversation_id: str) -> bool:
        """Delete a conversation"""
        try:
            conversation = self.get_conversation(db, conversation_id)
            if conversation:
                db.delete(conversation)
                db.commit()
                logger.info(f"Deleted conversation {conversation_id}")
                return True
            return False
        except Exception as e:
            db.rollback()
            logger.error(f"Error deleting conversation: {str(e)}")
            raise
    
    def add_message(self, db: Session, conversation_id: str, role: str, content: str, image_count: int = 0) -> Message:
        """Add a message to a conversation"""
        try:
            message = Message(
                conversation_id=conversation_id,
                role=role,
                content=content,
                image_count=image_count
            )
            db.add(message)
            
            conversation = self.get_conversation(db, conversation_id)
            if conversation:
                conversation.updated_at = datetime.now(timezone.utc)
            
            db.commit()
            db.refresh(message)
            
            return message
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error adding message: {str(e)}")
            raise
    
    def get_messages(self, db: Session, conversation_id: str) -> List[Message]:
        """Get all messages for a conversation"""
        return db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(Message.created_at).all()
    
    def add_conversation_image(self, db: Session, conversation_id: str, image_data: dict) -> ConversationImage:
        """Add an image to a conversation"""
        try:
            image = ConversationImage(
                conversation_id=conversation_id,
                image_id=image_data['image_id'],
                filename=image_data['filename'],
                original_url=image_data['original_url'],
                thumbnail_small_url=image_data.get('thumbnail_small_url'),
                thumbnail_medium_url=image_data.get('thumbnail_medium_url'),
                thumbnail_large_url=image_data.get('thumbnail_large_url'),
                description=image_data.get('description'),
                tags=image_data.get('tags'),
                colors=image_data.get('colors')
            )
            db.add(image)
            db.commit()
            db.refresh(image)
            
            return image
            
        except Exception as e:
            db.rollback()
            logger.error(f"Error adding conversation image: {str(e)}")
            raise
    
    def get_conversation_images(self, db: Session, conversation_id: str) -> List[ConversationImage]:
        """Get all images for a conversation"""
        return db.query(ConversationImage).filter(
            ConversationImage.conversation_id == conversation_id
        ).order_by(ConversationImage.uploaded_at).all()