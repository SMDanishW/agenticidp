from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from app.agents.validation import ValidationAgent


@pytest.mark.asyncio
async def test_validation_passes_clean_fields(ctx_extracted):
    mock_response = '{"valid": true, "errors": []}'
    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value=mock_response)

    with patch("app.agents.validation.get_client", return_value=mock_client):
        agent = ValidationAgent()
        ctx, result = await agent.execute(ctx_extracted)

    assert result.success
    assert ctx.validation_errors == []


@pytest.mark.asyncio
async def test_validation_reports_errors(ctx_extracted):
    mock_response = (
        '{"valid": false, "errors": ['
        '{"field": "due_date", "issue": "Date is in the past", "severity": "error"}'
        ']}'
    )
    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value=mock_response)

    with patch("app.agents.validation.get_client", return_value=mock_client):
        agent = ValidationAgent()
        ctx, result = await agent.execute(ctx_extracted)

    assert not result.success
    assert len(ctx.validation_errors) == 1
    assert ctx.validation_errors[0].field == "due_date"
