from fastapi import APIRouter, HTTPException
from models.agv import AGVCreate, AGVUpdate, AGVOut
from services import agv_service

router = APIRouter(tags=["agvs"])


@router.get("/agvs")
def list_agvs():
    return agv_service.get_all_agvs()


@router.post("/agvs")
def create_agv(agv: AGVCreate):
    agv_id = agv_service.create_agv(agv)
    return {"id": agv_id, "status": "ok"}


@router.get("/agvs/{agv_id}")
def get_agv(agv_id: int):
    agv = agv_service.get_agv(agv_id)
    if not agv:
        raise HTTPException(404, "AGV not found")
    return agv


@router.patch("/agvs/{agv_id}")
def update_agv(agv_id: int, update: AGVUpdate):
    agv_service.update_agv(agv_id, update)
    return {"status": "ok"}


@router.delete("/agvs/{agv_id}")
def delete_agv(agv_id: int):
    agv_service.delete_agv(agv_id)
    return {"status": "ok"}


@router.get("/agvs/{agv_id}/path")
def get_agv_path(agv_id: int):
    from engine.dispatch_loop import engine_state
    path = engine_state.agv_paths.get(agv_id, [])
    idx = engine_state.current_step_index.get(agv_id, 0)
    return {"agv_id": agv_id, "path": path, "current_index": idx}
