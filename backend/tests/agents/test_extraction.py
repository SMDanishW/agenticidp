from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from app.agents.extraction import ExtractionAgent
from app.models.schemas import DocumentType, JobContext


@pytest.mark.asyncio
async def test_extracts_invoice_fields(ctx_classified):
    mock_response = (
        '{"invoice_number": "1234", "vendor_name": "Acme Corp", '
        '"total": 1500.0, "currency": "USD", "confidence": 0.9}'
    )
    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value=mock_response)

    with patch("app.agents.extraction.get_client", return_value=mock_client):
        agent = ExtractionAgent()
        ctx, result = await agent.execute(ctx_classified)

    assert result.success
    assert ctx.extracted_fields["invoice_number"] == "1234"
    assert ctx.extracted_fields["vendor_name"] == "Acme Corp"
    assert result.confidence == pytest.approx(0.9)


@pytest.mark.asyncio
async def test_extraction_fails_on_bad_json(ctx_classified):
    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value="```\nnot json\n```")

    with patch("app.agents.extraction.get_client", return_value=mock_client):
        agent = ExtractionAgent()
        ctx, result = await agent.execute(ctx_classified)

    assert not result.success


@pytest.mark.asyncio
async def test_extraction_uses_vision_for_scanned():
    ctx = JobContext(
        file_path="x.pdf",
        file_name="x.pdf",
        is_scanned=True,
        document_type=DocumentType.INVOICE,
        page_images=["base64img"],
    )
    mock_response = '{"invoice_number": "42", "confidence": 0.75}'
    mock_client = AsyncMock()
    mock_client.complete_with_image = AsyncMock(return_value=mock_response)

    with patch("app.agents.extraction.get_client", return_value=mock_client):
        agent = ExtractionAgent()
        ctx, result = await agent.execute(ctx)

    assert result.success
    assert ctx.extracted_fields["invoice_number"] == "42"
    mock_client.complete_with_image.assert_called_once()
