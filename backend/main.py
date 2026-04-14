import asyncio
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from models import AgentEvent
from store import add_event, sessions
from detector import analyze_session, get_detection_config, update_detection_config

QUEUE_MAXSIZE = 5000
WORKER_COUNT = 4


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.event_queue = asyncio.Queue(maxsize=QUEUE_MAXSIZE)
    app.state.ingest_stats = {
        "enqueued": 0,
        "processed": 0,
        "duplicates": 0,
        "dropped": 0,
    }
    app.state.workers = [
        asyncio.create_task(_event_worker(app, worker_id))
        for worker_id in range(WORKER_COUNT)
    ]

    try:
        yield
    finally:
        for worker in getattr(app.state, "workers", []):
            worker.cancel()
        await asyncio.gather(*getattr(app.state, "workers", []), return_exceptions=True)


app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class DetectionConfigUpdate(BaseModel):
    loop_window: Optional[int] = None
    loop_threshold: Optional[float] = None
    drift_window_size: Optional[float] = None
    drift_jsd_threshold: Optional[float] = None
    failure_consec_threshold: Optional[int] = None
    failure_rate_threshold: Optional[float] = None


async def _event_worker(app: FastAPI, worker_id: int):
    while True:
        payload = await app.state.event_queue.get()
        try:
            added = add_event(payload)
            app.state.ingest_stats["processed"] += 1
            if not added:
                app.state.ingest_stats["duplicates"] += 1
        finally:
            app.state.event_queue.task_done()

@app.post("/events")
async def ingest_event(event: AgentEvent):
    try:
        app.state.event_queue.put_nowait(event.model_dump())
    except asyncio.QueueFull:
        app.state.ingest_stats["dropped"] += 1
        raise HTTPException(
            status_code=429,
            detail={
                "message": "Ingestion queue full. Retry with backoff.",
                "queue_size": app.state.event_queue.qsize(),
                "queue_max": QUEUE_MAXSIZE,
            },
        )

    app.state.ingest_stats["enqueued"] += 1
    return {
        "accepted": True,
        "queued": True,
        "queue_size": app.state.event_queue.qsize(),
        "queue_max": QUEUE_MAXSIZE,
    }


@app.get("/ingestion/health")
async def ingestion_health():
    return {
        "queue_size": app.state.event_queue.qsize(),
        "queue_max": QUEUE_MAXSIZE,
        "workers": WORKER_COUNT,
        "stats": app.state.ingest_stats,
    }


@app.get("/config/detection")
async def get_detection_runtime_config():
    return get_detection_config()


@app.patch("/config/detection")
async def patch_detection_runtime_config(payload: DetectionConfigUpdate):
    updated = update_detection_config(payload.model_dump(exclude_none=True))
    return {"updated": True, "config": updated}

@app.get("/sessions")
async def list_sessions():
    result = []
    for sid, events in sessions.items():
        analysis = analyze_session(events)
        result.append({"session_id": sid, "event_count": len(events), **analysis})
    return result

@app.get("/sessions/{session_id}")
async def get_session(session_id: str):
    events = sessions.get(session_id, [])
    analysis = analyze_session(events)
    return {"session_id": session_id, "events": events, **analysis}