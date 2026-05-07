from __future__ import annotations

import logging

from app.agents.audit import AuditAgent
from app.agents.classification import ClassificationAgent
from app.agents.correction import CorrectionAgent
from app.agents.extraction import ExtractionAgent
from app.agents.intake import IntakeAgent
from app.agents.ocr import OCRAgent
from app.agents.validation import ValidationAgent
from app.models.schemas import AgentName, AgentResult, JobContext, JobStatus
from app.services.event_bus import publish_event

logger = logging.getLogger(__name__)

# Canonical pipeline order — used by routes for retry state resets
AGENT_ORDER = [
    AgentName.INTAKE,
    AgentName.OCR,
    AgentName.CLASSIFICATION,
    AgentName.EXTRACTION,
    AgentName.VALIDATION,
    AgentName.CORRECTION,
    AgentName.AUDIT,
]

# These agents live inside the extraction loop; retrying them restarts the full loop
_LOOP_AGENTS = {AgentName.VALIDATION, AgentName.CORRECTION}


async def _emit(ctx: JobContext, result: AgentResult) -> None:
    try:
        await publish_event(ctx.job_id, {
            "type": "agent_complete",
            "agent": result.agent.value,
            "success": result.success,
            "confidence": result.confidence,
            "notes": result.notes,
            "retry": ctx.retry_count,
        })
    except Exception as exc:
        logger.warning("Event publish failed: %s", exc)


class DocumentPipeline:
    def __init__(self) -> None:
        self.intake = IntakeAgent()
        self.ocr = OCRAgent()
        self.classification = ClassificationAgent()
        self.extraction = ExtractionAgent()
        self.validation = ValidationAgent()
        self.correction = CorrectionAgent()
        self.audit = AuditAgent()

    async def run(self, ctx: JobContext, start_from: AgentName | None = None) -> JobContext:
        # Normalize: VALIDATION/CORRECTION retries restart the full extraction loop
        effective = AgentName.EXTRACTION if start_from in _LOOP_AGENTS else start_from
        sf = AGENT_ORDER.index(effective) if effective else 0

        logger.info(
            "Pipeline started job_id=%s file=%s start_from=%s",
            ctx.job_id, ctx.file_name, start_from,
        )

        # --- Stage 1: Intake ---
        if sf <= 0:
            ctx, result = await self.intake.execute(ctx)
            await _emit(ctx, result)
            if not result.success:
                ctx.status = JobStatus.FAILED
                logger.error("Intake failed: %s", result.errors)
                return ctx

        # --- Stage 2: OCR ---
        if sf <= 1:
            ctx, result = await self.ocr.execute(ctx)
            await _emit(ctx, result)
            if not result.success:
                if not ctx.is_scanned:
                    ctx.status = JobStatus.FAILED
                    logger.error("OCR failed: %s", result.errors)
                    return ctx
                logger.warning("OCR had no text output, proceeding with vision model")

        # --- Stage 3: Classification ---
        if sf <= 2:
            ctx, result = await self.classification.execute(ctx)
            await _emit(ctx, result)
            if not result.success:
                logger.warning("Classification failed, proceeding as UNKNOWN: %s", result.errors)

        # --- Stage 4+: Extract → Validate → Correct (self-healing loop) ---
        if sf <= 3:
            while ctx.retry_count <= ctx.max_retries:
                ctx, result = await self.extraction.execute(ctx)
                await _emit(ctx, result)
                if not result.success:
                    logger.error("Extraction failed attempt %d: %s", ctx.retry_count, result.errors)
                    if ctx.retry_count >= ctx.max_retries:
                        break
                    ctx.retry_count += 1
                    continue

                if result.confidence is not None and result.confidence < 0.5:
                    logger.warning("Extraction confidence too low (%.2f), triggering correction", result.confidence)
                    ctx, corr_result = await self.correction.execute(ctx)
                    await _emit(ctx, corr_result)
                    ctx.retry_count += 1
                    continue

                ctx, val_result = await self.validation.execute(ctx)
                await _emit(ctx, val_result)
                if val_result.success:
                    logger.info("Validation passed on attempt %d", ctx.retry_count)
                    break

                logger.warning(
                    "Validation failed attempt %d/%d: %s",
                    ctx.retry_count, ctx.max_retries, val_result.errors,
                )

                if ctx.retry_count >= ctx.max_retries:
                    logger.warning("Max retries reached — sending to human review")
                    ctx.human_review_required = True
                    ctx.human_review_reason = (
                        f"Validation failed after {ctx.max_retries} correction attempts"
                    )
                    break

                ctx, corr_result = await self.correction.execute(ctx)
                await _emit(ctx, corr_result)
                ctx.retry_count += 1

        # --- Stage 5: Audit ---
        ctx, result = await self.audit.execute(ctx)
        await _emit(ctx, result)

        try:
            await publish_event(ctx.job_id, {
                "type": "job_complete",
                "status": ctx.status.value,
                "overall_confidence": ctx.overall_confidence,
            })
        except Exception as exc:
            logger.warning("Terminal event publish failed: %s", exc)

        logger.info(
            "Pipeline complete job_id=%s status=%s confidence=%s",
            ctx.job_id, ctx.status, ctx.overall_confidence,
        )
        return ctx
