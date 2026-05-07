from __future__ import annotations

import pytest
from app.agents.intake import IntakeAgent
from app.models.schemas import JobContext


@pytest.mark.asyncio
async def test_intake_unknown_file(tmp_path):
    path = tmp_path / "doc.pdf"
    path.write_bytes(b"%PDF-1.4 fake pdf content")

    ctx = JobContext(file_path=str(path), file_name="doc.pdf", mime_type="application/pdf")
    agent = IntakeAgent()
    _, result = await agent.execute(ctx)

    assert result.success


@pytest.mark.asyncio
async def test_intake_missing_file():
    ctx = JobContext(file_path="/nonexistent/file.pdf", file_name="file.pdf")
    agent = IntakeAgent()
    _, result = await agent.execute(ctx)

    assert not result.success
    assert result.errors
