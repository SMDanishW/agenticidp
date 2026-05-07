from __future__ import annotations

import abc
from datetime import datetime

from app.models.schemas import AgentName, AgentResult, AgentTrace, JobContext


class BaseAgent(abc.ABC):
    name: AgentName

    @abc.abstractmethod
    async def run(self, ctx: JobContext) -> AgentResult:
        ...

    async def execute(self, ctx: JobContext) -> tuple[JobContext, AgentResult]:
        started_at = datetime.utcnow()
        result = await self.run(ctx)
        completed_at = datetime.utcnow()

        trace = AgentTrace(
            agent=self.name,
            started_at=started_at,
            completed_at=completed_at,
            success=result.success,
            confidence=result.confidence,
            notes=result.notes,
            retry_attempt=ctx.retry_count,
            output=result.output,
            errors=result.errors,
        )
        ctx.agent_trace.append(trace)
        return ctx, result
