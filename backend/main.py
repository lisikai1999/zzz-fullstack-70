import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db
from routers import warehouse, agv, task, websocket


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
    from engine.dispatch_loop import stop_engine
    await stop_engine()


app = FastAPI(title="AGV Dispatch System", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(warehouse.router, prefix="/api")
app.include_router(agv.router, prefix="/api")
app.include_router(task.router, prefix="/api")
app.include_router(websocket.router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
