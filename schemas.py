from pydantic import BaseModel
from typing import Optional

class MessageRequest(BaseModel):
    conversation_id: Optional[int] = None
    content: str