from pydantic import BaseModel
from typing import Optional
from datetime import datetime


# Request schema
class MessageRequest(BaseModel):
    conversation_id: Optional[int] = None
    content: str


# Response schema for a single message
class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


# Response schema for sidebar conversations
class ConversationResponse(BaseModel):
    id: int
    title: str
    updated_at: datetime

    class Config:
        from_attributes = True