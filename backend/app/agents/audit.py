from __future__ import annotations

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, JobContext, JobStatus


class AuditAgent(BaseAgent):
    name = AgentName.AUDIT

    async def run(self, ctx: JobContext) -> AgentResult:
        # Compute overall confidence as weighted average of agent confidences
        confidences = [
            t.confidence for t in ctx.agent_trace if t.confidence is not None
        ]
        overall = sum(confidences) / len(confidences) if confidences else None
        ctx.overall_confidence = overall

        # Determine final status
        if ctx.human_review_required:
            ctx.status = JobStatus.HUMAN_REVIEW
        else:
            ctx.status = JobStatus.COMPLETED

        correction_count = sum(
            1 for t in ctx.agent_trace if t.agent == AgentName.CORRECTION
        )

        summary = {
            "job_id": ctx.job_id,
            "document_type": ctx.document_type,
            "overall_confidence": overall,
            "total_agents_executed": len(ctx.agent_trace),
            "correction_attempts": correction_count,
            "validation_errors": len(ctx.validation_errors),
            "human_review_required": ctx.human_review_required,
            "final_status": ctx.status,
        }

        return AgentResult(
            agent=self.name,
            success=True,
            confidence=overall,
            output=summary,
            notes=(
                f"Audit complete. confidence={f'{overall:.2f}' if overall is not None else 'N/A'}, "
                f"corrections={correction_count}, status={ctx.status}"
            ),
        )
