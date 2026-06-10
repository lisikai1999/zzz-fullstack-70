from database import get_db
from models.agv import AGVCreate, AGVUpdate


def get_all_agvs() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM agvs").fetchall()
        return [dict(r) for r in rows]


def get_agv(agv_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM agvs WHERE id = ?", (agv_id,)).fetchone()
        return dict(row) if row else None


def create_agv(agv: AGVCreate) -> int:
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO agvs (name, x, y, battery_level, speed) VALUES (?, ?, ?, ?, ?)",
            (agv.name, agv.x, agv.y, agv.battery_level, agv.speed),
        )
        conn.commit()
        return cur.lastrowid


def update_agv(agv_id: int, update: AGVUpdate):
    with get_db() as conn:
        fields = []
        values = []
        for field, val in update.model_dump(exclude_none=True).items():
            fields.append(f"{field} = ?")
            values.append(val)
        if not fields:
            return
        values.append(agv_id)
        conn.execute(f"UPDATE agvs SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()


def update_agv_dict(agv_id: int, data: dict):
    with get_db() as conn:
        fields = []
        values = []
        for k, v in data.items():
            if k == "id":
                continue
            fields.append(f"{k} = ?")
            values.append(v)
        if not fields:
            return
        values.append(agv_id)
        conn.execute(f"UPDATE agvs SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()


def delete_agv(agv_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM agvs WHERE id = ?", (agv_id,))
        conn.commit()
