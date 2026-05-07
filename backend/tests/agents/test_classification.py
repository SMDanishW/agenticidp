from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from app.agents.classification import ClassificationAgent
from app.models.schemas import DocumentType, JobContext


@pytest.mark.asyncio
async def test_classifies_invoice(ctx_with_text):
    mock_response = '{"document_type": "invoice", "confidence": 0.95, "reasoning": "Has invoice number and total"}'

    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value=mock_response)

    with patch("app.agents.classification.get_client", return_value=mock_client):
        agent = ClassificationAgent()
        ctx, result = await agent.execute(ctx_with_text)

    assert result.success
    assert ctx.document_type == DocumentType.INVOICE
    assert result.confidence == pytest.approx(0.95)


@pytest.mark.asyncio
async def test_classifies_unknown_on_bad_json(ctx_with_text):
    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(return_value="not valid json at all")

    with patch("app.agents.classification.get_client", return_value=mock_client):
        agent = ClassificationAgent()
        ctx, result = await agent.execute(ctx_with_text)

    assert not result.success
    assert ctx.document_type == DocumentType.UNKNOWN


@pytest.mark.asyncio
async def test_uses_vision_when_no_text():
    ctx = JobContext(
        file_path="x.pdf",
        file_name="x.pdf",
        is_scanned=True,
        page_images=["base64imagedata"],
    )
    mock_response = '{"document_type": "receipt", "confidence": 0.80, "reasoning": "Looks like a receipt"}'

    mock_client = AsyncMock()
    mock_client.complete_with_image = AsyncMock(return_value=mock_response)

    with patch("app.agents.classification.get_client", return_value=mock_client):
        agent = ClassificationAgent()
        ctx, result = await agent.execute(ctx)

    assert result.success
    assert ctx.document_type == DocumentType.RECEIPT
    mock_client.complete_with_image.assert_called_once()


@pytest.mark.asyncio
async def test_fails_with_no_text_and_no_images():
    ctx = JobContext(file_path="x.pdf", file_name="x.pdf")
    mock_client = AsyncMock()

    with patch("app.agents.classification.get_client", return_value=mock_client):
        agent = ClassificationAgent()
        ctx, result = await agent.execute(ctx)

    assert not result.success
