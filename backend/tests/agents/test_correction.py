from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from app.agents.correction import CorrectionAgent
from app.models.schemas import ValidationError


@pytest.mark.asyncio
async def test_targeted_reextraction_merges_fields(ctx_extracted):
    ctx_extracted.validation_errors = [
        ValidationError(field="total", issue="Negative total", severity="error")
    ]
    ctx_extracted.retry_count = 0

    mock_response = '{"total": 1500.0, "confidence": 0.8}'
    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value=mock_response)

    with patch("app.agents.correction.get_client", return_value=mock_client):
        agent = CorrectionAgent()
        ctx, result = await agent.execute(ctx_extracted)

    assert result.success
    assert ctx.extracted_fields["total"] == 1500.0


@pytest.mark.asyncio
async def test_visual_model_strategy_sets_flag(ctx_extracted):
    ctx_extracted.retry_count = 1  # triggers visual_model strategy
    ctx_extracted.validation_errors = [
        ValidationError(field="total", issue="Missing", severity="error")
    ]

    agent = CorrectionAgent()
    ctx, result = await agent.execute(ctx_extracted)

    assert result.success
    assert ctx.is_scanned  # flag set for next extraction pass


@pytest.mark.asyncio
async def test_no_error_fields_returns_success_immediately(ctx_extracted):
    ctx_extracted.validation_errors = []
    ctx_extracted.retry_count = 0

    agent = CorrectionAgent()
    ctx, result = await agent.execute(ctx_extracted)

    assert result.success
