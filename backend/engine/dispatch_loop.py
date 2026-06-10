import asyncio
from services.dispatch_service import DispatchState, tick
from config import TICK_INTERVAL_MS

engine_state = DispatchState()
_engine_task: asyncio.Task | None = None
_running = False


async def _engine_loop():
    global _running
    interval = TICK_INTERVAL_MS / 1000.0
    while _running:
        try:
            delta = tick(engine_state)
            from routers.websocket import broadcast
            await broadcast(delta)
        except Exception as e:
            import traceback
            print(f"[Engine] Tick error: {e}")
            traceback.print_exc()
        await asyncio.sleep(interval)


async def start_engine():
    global _engine_task, _running
    if _running:
        return
    _running = True
    engine_state.reset()
    engine_state.load_map()
    engine_state.load_volatile_state()
    engine_state.restore_reservations_from_db()
    _engine_task = asyncio.create_task(_engine_loop())


async def stop_engine():
    global _engine_task, _running
    _running = False
    if _engine_task:
        _engine_task.cancel()
        try:
            await _engine_task
        except asyncio.CancelledError:
            pass
        _engine_task = None
    # Persist reservation table on stop
    engine_state.sync_reservations_to_db()


async def step_engine():
    """Execute a single tick (debug mode)."""
    if not engine_state.adjacency:
        engine_state.load_map()
    delta = tick(engine_state)
    from routers.websocket import broadcast
    await broadcast(delta)
    return delta


def is_running() -> bool:
    return _running
