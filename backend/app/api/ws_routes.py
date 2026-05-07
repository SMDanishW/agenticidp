from __future__ import annotations

import json
import os

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.models.database import async_session_factory
from app.services.auth import decode_token, get_user_by_email
from app.services.job_store import load_job

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
TERMINAL_STATUSES = {"completed", "failed", "human_review"}

ws_router = APIRouter()


@ws_router.websocket("/api/v1/jobs/{job_id}/ws")
async def job_websocket(websocket: WebSocket, job_id: str, token: str | None = None) -> None:
    # Verify auth token passed as query param
    if not token:
        await websocket.close(code=4001)
        return
    try:
        claims = decode_token(token)
    except Exception:
        await websocket.close(code=4001)
        return

    # Load user and job, then enforce ownership before streaming any data.
    async with async_session_factory() as session:
        user = await get_user_by_email(session, claims["email"])
        if user is None or not user.is_active:
            await websocket.close(code=4001)
            return

        job = await load_job(session, job_id)

    if not job:
        await websocket.accept()
        await websocket.send_json({"type": "error", "message": "Job not found"})
        await websocket.close()
        return

    if user.role != "admin" and job.user_id and job.user_id != user.id:
        await websocket.close(code=4003)
        return

    await websocket.accept()

    # Send current job state immediately so UI can render existing trace
    await websocket.send_json({
        "type": "job_state",
        "status": job.status,
        "document_type": job.document_type,
        "agent_trace": job.agent_trace,
        "overall_confidence": job.overall_confidence,
        "extracted_fields": job.extracted_fields,
        "validation_errors": job.validation_errors,
        "human_review_required": job.human_review_required,
    })

    # If already terminal, nothing more to stream
    if job.status in TERMINAL_STATUSES:
        await websocket.close()
        return

    # Subscribe to Redis and forward live events
    redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    pubsub = redis.pubsub()
    await pubsub.subscribe(f"job:{job_id}")

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            data: str = message["data"]
            await websocket.send_text(data)

            event = json.loads(data)
            if event.get("type") == "job_complete":
                break
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(f"job:{job_id}")
        await redis.aclose()