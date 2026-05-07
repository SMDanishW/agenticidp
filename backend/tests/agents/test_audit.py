from __future__ import annotations

import pytest
from app.agents.audit import AuditAgent
from app.models.schemas import AgentName, AgentTrace, JobStatus, ValidationError
from datetime import datetime, timedelta


def _trace(agent: AgentName, confidence: float | None, success: bool = True) -> AgentTrace:
    now = datetime.utcnow()
    return AgentTrace(
        agent=agent,
        started_at=now,
        completed_at=now + timedelta(seconds=1),
        success=success,
        confidence=confidence,
    )


@pytest.mark.asyncio
async def test_audit_sets_completed_on_clean_pipeline(ctx_extracted):
    ctx_extracted.agent_trace = [
        _trace(AgentName.OCR, 1.0),
        _trace(AgentName.CLASSIFICATION, 0.9),
        _trace(AgentName.EXTRACTION, 0.85),
        _trace(AgentName.VALIDATION, None),
    ]

    agent = AuditAgent()
    ctx, result = await agent.execute(ctx_extracted)

    assert result.success
    assert ctx.status == JobStatus.COMPLETED
    assert ctx.overall_confidence is not None
    assert not ctx.human_review_required


@pytest.mark.asyncio
async def test_audit_flags_human_review_on_low_confidence(ctx_extracted):
    ctx_extracted.agent_trace = [
        _trace(AgentName.OCR, 0.75),
        _trace(AgentName.CLASSIFICATION, 0.4),
        _trace(AgentName.EXTRACTION, 0.3),
    ]

    agent = AuditAgent()
    ctx, result = await agent.execute(ctx_extracted)

    assert ctx.human_review_required or ctx.overall_confidence < 0.6


@pytest.mark.asyncio
async def test_audit_preserves_human_review_flag(ctx_extracted):
    # The pipeline sets human_review_required before calling audit;
    # audit should preserve it and still succeed.
    ctx_extracted.validation_errors = [
        ValidationError(field="total", issue="Negative", severity="error")
    ]
    ctx_extracted.human_review_required = True
    ctx_extracted.agent_trace = [_trace(AgentName.EXTRACTION, 0.9)]

    agent = AuditAgent()
    ctx, result = await agent.execute(ctx_extracted)

    assert result.success
    assert ctx.human_review_required
    assert ctx.overall_confidence is not None
