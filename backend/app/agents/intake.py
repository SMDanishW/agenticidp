from __future__ import annotations

import mimetypes
from pathlib import Path

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, JobContext, JobStatus


class IntakeAgent(BaseAgent):
    name = AgentName.INTAKE

    async def run(self, ctx: JobContext) -> AgentResult:
        path = Path(ctx.file_path)

        if not path.exists():
            return AgentResult(
                agent=self.name,
                success=False,
                errors=[f"File not found: {ctx.file_path}"],
            )

        if not path.is_file():
            return AgentResult(
                agent=self.name,
                success=False,
                errors=[f"Path is not a file: {ctx.file_path}"],
            )

        suffix = path.suffix.lower()
        if suffix not in {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
            return AgentResult(
                agent=self.name,
                success=False,
                errors=[f"Unsupported file type: {suffix}"],
            )

        # Detect mime type
        mime, _ = mimetypes.guess_type(str(path))
        ctx.mime_type = mime

        # Images are always treated as scanned
        if suffix in {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
            ctx.is_scanned = True

        ctx.status = JobStatus.PROCESSING

        return AgentResult(
            agent=self.name,
            success=True,
            output={"file_size_bytes": path.stat().st_size, "mime_type": mime},
            notes=f"Intake complete. is_scanned={ctx.is_scanned}",
        )
