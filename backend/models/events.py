from pydantic import BaseModel
from typing import Optional


class EventOut(BaseModel):
    id: int
    event_type: str
    description: Optional[str] = None
    involved_agv_ids: Optional[str] = None
    created_at: Optional[str] = None
