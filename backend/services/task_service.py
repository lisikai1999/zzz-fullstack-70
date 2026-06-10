from database import get_db
from models.task import TaskCreate, TaskUpdate


def get_all_tasks(status: str | None = None) -> list[dict]:
    with get_db() as conn:
        if status:
            rows = conn.execute("SELECT * FROM tasks WHERE status = ? ORDER BY priority, created_at", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks ORDER BY priority, created_at").fetchall()
        return [dict(r) for r in rows]


def get_task(task_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None


def create_task(task: TaskCreate) -> int:
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (pickup_x, pickup_y, dropoff_x, dropoff_y, priority) VALUES (?, ?, ?, ?, ?)",
            (task.pickup_x, task.pickup_y, task.dropoff_x, task.dropoff_y, task.priority),
        )
        conn.commit()
        return cur.lastrowid


def update_task(task_id: int, update: TaskUpdate):
    with get_db() as conn:
        fields = []
        values = []
        for field, val in update.model_dump(exclude_none=True).items():
            fields.append(f"{field} = ?")
            values.append(val)
        if not fields:
            return
        values.append(task_id)
        conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()


def delete_task(task_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()


def assign_task(task_id: int, agv_id: int):
    with get_db() as conn:
        conn.execute(
            "UPDATE tasks SET status = 'assigned', assigned_agv_id = ? WHERE id = ?",
            (agv_id, task_id),
        )
        conn.execute(
            "UPDATE agvs SET current_task_id = ?, status = 'moving' WHERE id = ?",
            (task_id, agv_id),
        )
        conn.commit()


def complete_task(task_id: int, agv_id: int):
    with get_db() as conn:
        conn.execute(
            "UPDATE tasks SET status = 'completed', completed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (task_id,),
        )
        conn.execute(
            "UPDATE agvs SET current_task_id = NULL, status = 'idle' WHERE id = ?",
            (agv_id,),
        )
        conn.commit()
