from __future__ import annotations

import csv
import io
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import get_session
from app.models.db_models import Job
from app.models.schemas import AgentName, JobContext, JobResponse
from app.models.user import User
from app.orchestrator.pipeline import AGENT_ORDER
from app.services.auth import decode_token, get_current_user, require_admin
from app.services.job_store import list_jobs, load_job, job_to_ctx, save_job
from app.services.storage import save_upload
from app.worker.tasks import process_document

router = APIRouter(prefix="/api/v1")

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/bmp",
    "image/webp",
}

# Fields to reset on the DB job when retrying from each agent
_STATE_RESETS: dict[str, dict] = {
    "ocr": {
        "is_scanned": False,
        "document_type": "unknown",
        "extracted_fields": {},
        "validation_errors": [],
        "overall_confidence": None,
        "human_review_required": False,
        "human_review_reason": None,
        "retry_count": 0,
    },
    "classification": {
        "document_type": "unknown",
        "extracted_fields": {},
        "validation_errors": [],
        "overall_confidence": None,
        "human_review_required": False,
        "human_review_reason": None,
        "retry_count": 0,
    },
    "extraction": {
        "extracted_fields": {},
        "validation_errors": [],
        "overall_confidence": None,
        "human_review_required": False,
        "human_review_reason": None,
        "retry_count": 0,
    },
    "validation": {
        "extracted_fields": {},
        "validation_errors": [],
        "overall_confidence": None,
        "human_review_required": False,
        "human_review_reason": None,
        "retry_count": 0,
    },
    "correction": {
        "overall_confidence": None,
        "human_review_required": False,
        "human_review_reason": None,
        "retry_count": 0,
    },
    "audit": {
        "overall_confidence": None,
        "human_review_required": False,
        "human_review_reason": None,
        "retry_count": 0,
    },
}


@router.post("/jobs", status_code=202)
async def create_job(
    file: UploadFile,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(get_current_user),
) -> dict:
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{file.content_type}'. Allowed: PDF, PNG, JPEG, TIFF, BMP, WEBP.",
        )

    file_bytes = await file.read()
    file_name = file.filename or f"upload_{uuid.uuid4()}"
    file_path = save_upload(file_bytes, file_name)

    ctx = JobContext(
        file_path=file_path,
        file_name=file_name,
        mime_type=file.content_type,
    )
    await save_job(session, ctx, user_id=_.id)
    process_document.delay(ctx.job_id)
    return {"job_id": ctx.job_id, "status": ctx.status}


@router.get("/jobs/{job_id}/file")
async def get_job_file(
    job_id: str,
    token: str | None = None,
    session: AsyncSession = Depends(get_session),
) -> FileResponse:
    if not token:
        raise HTTPException(status_code=401, detail="Token required")
    decode_token(token)

    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    file_path = Path(job.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=str(file_path),
        media_type=job.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{job.file_name}"'},
    )


@router.get("/jobs/{job_id}/export")
async def export_job(
    job_id: str,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Response:
    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_ownership(job, current_user)

    fields = job.extracted_fields or {}
    base_name = Path(job.file_name).stem

    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["field", "value"])
        for k, v in fields.items():
            writer.writerow([k, v if not isinstance(v, (dict, list)) else json.dumps(v)])
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{base_name}.csv"'},
        )

    return Response(
        content=json.dumps(fields, indent=2, default=str),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{base_name}.json"'},
    )


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> JobResponse:
    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_ownership(job, current_user)
    return _ctx_to_response(job_to_ctx(job), job)


@router.get("/jobs", response_model=list[JobResponse])
async def list_all_jobs(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[JobResponse]:
    user_id = None if current_user.role == "admin" else current_user.id
    jobs = await list_jobs(session, skip=skip, limit=limit, user_id=user_id)
    return [_ctx_to_response(job_to_ctx(j), j) for j in jobs]


@router.post("/jobs/{job_id}/retry/{agent_name}", status_code=202)
async def retry_from_agent(
    job_id: str,
    agent_name: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    if agent_name not in _STATE_RESETS:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot retry from agent '{agent_name}'. Retryable agents: {list(_STATE_RESETS)}",
        )

    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_ownership(job, current_user)

    # Find index of the agent being retried
    try:
        retry_agent = AgentName(agent_name)
        agent_idx = AGENT_ORDER.index(retry_agent)
    except (ValueError, IndexError):
        raise HTTPException(status_code=400, detail=f"Unknown agent: {agent_name}")

    # Keep only trace entries for agents that run before the retry point
    keep = {a.value for a in AGENT_ORDER[:agent_idx]}
    job.agent_trace = [t for t in (job.agent_trace or []) if t.get("agent") in keep]

    # Reset downstream state
    resets = _STATE_RESETS[agent_name]
    for field, value in resets.items():
        setattr(job, field, value)

    job.status = "processing"
    await session.commit()

    process_document.delay(job_id, agent_name)
    return {"job_id": job_id, "retry_from": agent_name}


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_job(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    _check_ownership(job, current_user)

    file_path = Path(job.file_path)
    if file_path.exists():
        file_path.unlink(missing_ok=True)

    await session.delete(job)
    await session.commit()


@router.get("/review", response_model=list[JobResponse])
async def list_review_queue(
    session: AsyncSession = Depends(get_session),
    _: User = Depends(get_current_user),
) -> list[JobResponse]:
    result = await session.execute(
        select(Job)
        .where(Job.human_review_required == True)  # noqa: E712
        .order_by(Job.created_at.desc())
    )
    jobs = list(result.scalars().all())
    return [_ctx_to_response(job_to_ctx(j), j) for j in jobs]


@router.post("/review/{job_id}/approve", status_code=200)
async def approve_review(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(get_current_user),
) -> dict:
    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job.human_review_required = False
    job.status = "completed"
    await session.commit()
    return {"message": "Job approved"}


@router.post("/review/{job_id}/reject", status_code=200)
async def reject_review(
    job_id: str,
    session: AsyncSession = Depends(get_session),
    _: User = Depends(get_current_user),
) -> dict:
    job = await load_job(session, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    job.status = "pending"
    job.human_review_required = False
    job.human_review_reason = None
    job.retry_count = 0
    job.extracted_fields = {}
    job.validation_errors = []
    job.agent_trace = []
    job.overall_confidence = None
    await session.commit()

    process_document.delay(job_id)
    return {"message": "Job re-queued for processing"}


@router.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok"})


def _check_ownership(job: Job, user: User) -> None:
    """Raises 403 if the user doesn't own the job and isn't an admin."""
    if user.role == "admin":
        return
    if job.user_id and job.user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")


def _ctx_to_response(ctx: JobContext, job: Job) -> JobResponse:
    return JobResponse(
        job_id=ctx.job_id,
        status=ctx.status,
        document_type=ctx.document_type,
        file_name=job.file_name,
        mime_type=job.mime_type,
        extracted_fields=ctx.extracted_fields,
        overall_confidence=ctx.overall_confidence,
        validation_errors=ctx.validation_errors,
        human_review_required=ctx.human_review_required,
        agent_trace=ctx.agent_trace,
        created_at=ctx.created_at,
    )