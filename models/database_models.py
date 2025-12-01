from sqlalchemy import Column, String, DateTime, ForeignKey, Integer, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from database import Base  # Imported from your converted database.py
import uuid


class Conversation(Base):
    __tablename__ = "conversations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False, default="New Chat")
    azure_index_name = Column(String, unique=True, nullable=False)
    designer_id = Column(String, default="demo-designer")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    images = relationship("ConversationImage", back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String, ForeignKey("conversations.id"), nullable=False)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    image_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    conversation = relationship("Conversation", back_populates="messages")


class ConversationImage(Base):
    __tablename__ = "conversation_images"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String, ForeignKey("conversations.id"), nullable=False)
    image_id = Column(String, unique=True, nullable=False)
    filename = Column(String, nullable=False)
    original_url = Column(String, nullable=False)
    thumbnail_small_url = Column(String)
    thumbnail_medium_url = Column(String)
    thumbnail_large_url = Column(String)
    description = Column(Text)
    tags = Column(Text)
    colors = Column(String)
    uploaded_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    conversation = relationship("Conversation", back_populates="images")