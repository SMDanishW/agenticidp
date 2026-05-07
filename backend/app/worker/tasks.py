from __future__ import annotations

import asyncio
import logging

from app.worker.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="process_document", bind=True, max_retries=0)
def process_document(self, job_id: str, start_from: str | None = None) -> None:
    asyncio.run(_async_process(job_id, start_from))


async def _async_process(job_id: str, start_from: str | None = None) -> None:
    # Import heavy deps inside the coroutine so they resolve after the new event
    # loop is running (avoids closed-loop errors on the second+ Celery task).
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.models.database import DATABASE_URL
    from app.models.schemas import AgentName
    from app.orchestrator.pipeline import DocumentPipeline
    from app.services import openrouter as openrouter_mod
    from app.services.job_store import job_to_ctx, load_job, save_job

    # Fresh engine + session factory for this event loop.
    # The module-level engine is bound to a previous loop and must not be reused.
    engine = create_async_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    # Force a fresh InferenceRouter (httpx clients are also loop-bound).
    openrouter_mod._client = None

    try:
        async with session_factory() as session:
            job = await load_job(session, job_id)
            if not job:
                logger.error("process_document: job %s not found", job_id)
                return
            ctx = job_to_ctx(job)

        sf_agent = AgentName(start_from) if start_from else None
        pipeline = DocumentPipeline()
        ctx = await pipeline.run(ctx, start_from=sf_agent)

        async with session_factory() as session:
            await save_job(session, ctx)

        logger.info("process_document: job %s finished status=%s", job_id, ctx.status)
    finally:
        # Close httpx connections while the loop is still alive.
        if openrouter_mod._client is not None:
            await openrouter_mod._client.close()
            openrouter_mod._client = None
        # Drain the connection pool before asyncio.run() destroys the loop.
        await engine.dispose()
