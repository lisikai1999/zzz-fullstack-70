from pydantic import BaseModel
from typing import Optional


class TaskCreate(BaseModel):
    pickup_x: int
    pickup_y: int
    dropoff_x: int
    dropoff_y: int
    priority: int = 5


class TaskUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[int] = None
    assigned_agv_id: Optional[int] = None


class TaskOut(BaseModel):
    id: int
    pickup_x: int
    pickup_y: int
    dropoff_x: int
    dropoff_y: int
    priority: int
    status: str
    assigned_agv_id: Optional[int] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None
