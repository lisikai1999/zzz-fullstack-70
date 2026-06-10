import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

_connections: list[WebSocket] = []


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _connections.append(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        _connections.remove(ws)


async def broadcast(data: dict):
    msg = json.dumps(data)
    disconnected = []
    for ws in _connections:
        try:
            await ws.send_text(msg)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        _connections.remove(ws)


@router.post("/api/dispatch/start")
async def start_dispatch():
    from engine.dispatch_loop import start_engine
    await start_engine()
    return {"status": "started"}


@router.post("/api/dispatch/stop")
async def stop_dispatch():
    from engine.dispatch_loop import stop_engine
    await stop_engine()
    return {"status": "stopped"}


@router.get("/api/dispatch/status")
def dispatch_status():
    from engine.dispatch_loop import is_running, engine_state
    return {"running": is_running(), "timestep": engine_state.timestep}


@router.post("/api/dispatch/step")
async def dispatch_step():
    from engine.dispatch_loop import step_engine
    delta = await step_engine()
    return delta


@router.get("/api/events")
def list_events(limit: int = 50):
    from database import get_db
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM events ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
