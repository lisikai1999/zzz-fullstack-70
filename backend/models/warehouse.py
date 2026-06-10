from pydantic import BaseModel
from typing import Optional


class NodeCreate(BaseModel):
    x: int
    y: int
    node_type: str = "floor"
    label: Optional[str] = None


class NodeOut(BaseModel):
    id: int
    x: int
    y: int
    node_type: str
    label: Optional[str] = None


class EdgeCreate(BaseModel):
    from_x: int
    from_y: int
    to_x: int
    to_y: int
    direction: str = "bidirectional"
    weight: float = 1.0


class EdgeOut(BaseModel):
    id: int
    from_x: int
    from_y: int
    to_x: int
    to_y: int
    direction: str
    weight: float


class MapData(BaseModel):
    nodes: list[NodeCreate]
    edges: list[EdgeCreate]


class ChargerCreate(BaseModel):
    x: int
    y: int
    total_slots: int = 1


class ChargerOut(BaseModel):
    id: int
    x: int
    y: int
    total_slots: int
    occupied_slots: int
