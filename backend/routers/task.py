from fastapi import APIRouter, HTTPException
from models.task import TaskCreate, TaskUpdate, TaskOut
from services import task_service

router = APIRouter(tags=["tasks"])


@router.get("/tasks")
def list_tasks(status: str | None = None):
    return task_service.get_all_tasks(status)


@router.post("/tasks")
def create_task(task: TaskCreate):
    task_id = task_service.create_task(task)
    return {"id": task_id, "status": "ok"}


@router.get("/tasks/{task_id}")
def get_task(task_id: int):
    task = task_service.get_task(task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    return task


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, update: TaskUpdate):
    task_service.update_task(task_id, update)
    return {"status": "ok"}


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    task_service.delete_task(task_id)
    return {"status": "ok"}
