from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import Job
from app.models.schemas import (
    AgentTrace,
    DocumentType,
    JobContext,
    JobStatus,
    ValidationError,
)


async def save_job(session: AsyncSession, ctx: JobContext, user_id: str | None = None) -> None:
    trace_data = [t.model_dump(mode="json") for t in ctx.agent_trace]
    errors_data = [e.model_dump() for e in ctx.validation_errors]

    existing = await session.get(Job, ctx.job_id)

    if existing is None:
        job = Job(
            job_id=ctx.job_id,
            status=ctx.status.value,
            file_path=ctx.file_path,
            file_name=ctx.file_name,
            mime_type=ctx.mime_type,
            is_scanned=ctx.is_scanned,
            document_type=ctx.document_type.value,
            extracted_fields=ctx.extracted_fields,
            validation_errors=errors_data,
            agent_trace=trace_data,
            overall_confidence=ctx.overall_confidence,
            human_review_required=ctx.human_review_required,
            human_review_reason=ctx.human_review_reason,
            retry_count=ctx.retry_count,
            created_at=ctx.created_at,
            user_id=user_id,
        )
        session.add(job)
    else:
        existing.status = ctx.status.value
        existing.is_scanned = ctx.is_scanned
        existing.document_type = ctx.document_type.value
        existing.extracted_fields = ctx.extracted_fields
        existing.validation_errors = errors_data
        existing.agent_trace = trace_data
        existing.overall_confidence = ctx.overall_confidence
        existing.human_review_required = ctx.human_review_required
        existing.human_review_reason = ctx.human_review_reason
        existing.retry_count = ctx.retry_count

    await session.commit()


async def load_job(session: AsyncSession, job_id: str) -> Job | None:
    return await session.get(Job, job_id)


async def list_jobs(
    session: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    user_id: str | None = None,
) -> list[Job]:
    q = select(Job).order_by(Job.created_at.desc()).offset(skip).limit(limit)
    if user_id is not None:
        q = q.where(Job.user_id == user_id)
    result = await session.execute(q)
    return list(result.scalars().all())


def job_to_ctx(job: Job) -> JobContext:
    return JobContext(
        job_id=job.job_id,
        status=JobStatus(job.status),
        file_path=job.file_path,
        file_name=job.file_name,
        mime_type=job.mime_type,
        is_scanned=job.is_scanned,
        document_type=DocumentType(job.document_type),
        extracted_fields=job.extracted_fields or {},
        validation_errors=[ValidationError(**e) for e in (job.validation_errors or [])],
        agent_trace=[AgentTrace(**t) for t in (job.agent_trace or [])],
        overall_confidence=job.overall_confidence,
        human_review_required=job.human_review_required,
        human_review_reason=job.human_review_reason,
        retry_count=job.retry_count,
        created_at=job.created_at,
    )
