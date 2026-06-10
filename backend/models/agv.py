from pydantic import BaseModel
from typing import Optional


class AGVCreate(BaseModel):
    name: str
    x: int
    y: int
    battery_level: float = 100.0
    speed: float = 1.0


class AGVUpdate(BaseModel):
    x: Optional[int] = None
    y: Optional[int] = None
    battery_level: Optional[float] = None
    status: Optional[str] = None
    current_task_id: Optional[int] = None


class AGVOut(BaseModel):
    id: int
    name: str
    x: int
    y: int
    battery_level: float
    status: str
    current_task_id: Optional[int] = None
    speed: float
