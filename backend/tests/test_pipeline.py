"""Integration test: full pipeline with mocked LLM and real (tiny) PDF bytes."""
from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.models.schemas import DocumentType, JobContext, JobStatus
from app.orchestrator.pipeline import DocumentPipeline

# Minimal valid PDF (empty page, no text — forces scanned path)
_EMPTY_PDF = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/MediaBox[0 0 3 3]>>endobj\n"
    b"xref\n0 4\n0000000000 65535 f\n"
    b"0000000009 00000 n\n"
    b"0000000058 00000 n\n"
    b"0000000115 00000 n\n"
    b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"
)


@pytest.fixture
def pdf_ctx(tmp_path) -> JobContext:
    path = tmp_path / "test.pdf"
    path.write_bytes(_EMPTY_PDF)
    return JobContext(file_path=str(path), file_name="test.pdf", mime_type="application/pdf")


@pytest.mark.asyncio
async def test_pipeline_text_pdf_completes(tmp_path):
    """Digital PDF with extractable text runs the full pipeline to completion."""
    path = tmp_path / "invoice.pdf"
    path.write_bytes(_EMPTY_PDF)

    ctx = JobContext(file_path=str(path), file_name="invoice.pdf", mime_type="application/pdf")

    classification_json = '{"document_type": "invoice", "confidence": 0.92, "reasoning": "Has invoice fields"}'
    extraction_json = (
        '{"invoice_number": "INV-001", "vendor_name": "Test Co", '
        '"total": 500.0, "currency": "USD", "confidence": 0.88}'
    )
    validation_json = '{"valid": true, "errors": []}'

    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(side_effect=[
        classification_json,
        extraction_json,
        validation_json,
    ])

    mock_page = MagicMock()
    mock_page.extract_text.return_value = "INVOICE #INV-001\nVendor: Test Co\nTotal: $500"
    mock_pdf = MagicMock()
    mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
    mock_pdf.__exit__ = MagicMock(return_value=False)
    mock_pdf.pages = [mock_page]

    with patch("app.agents.ocr._HAS_PDFPLUMBER", True), \
         patch("pdfplumber.open", return_value=mock_pdf), \
         patch("app.agents.classification.get_client", return_value=mock_client), \
         patch("app.agents.extraction.get_client", return_value=mock_client), \
         patch("app.agents.validation.get_client", return_value=mock_client), \
         patch("app.services.event_bus.publish_event", new_callable=AsyncMock):

        pipeline = DocumentPipeline()
        result_ctx = await pipeline.run(ctx)

    assert result_ctx.status == JobStatus.COMPLETED
    assert result_ctx.document_type == DocumentType.INVOICE
    assert result_ctx.extracted_fields.get("invoice_number") == "INV-001"
    assert result_ctx.overall_confidence is not None
    assert not result_ctx.human_review_required


@pytest.mark.asyncio
async def test_pipeline_retry_from_classification(tmp_path):
    """Retry from classification skips intake and OCR."""
    path = tmp_path / "doc.pdf"
    path.write_bytes(_EMPTY_PDF)

    ctx = JobContext(
        file_path=str(path),
        file_name="doc.pdf",
        mime_type="application/pdf",
        raw_text="Receipt for $50 at Coffee Shop",
        page_texts=["Receipt for $50 at Coffee Shop"],
    )

    classification_json = '{"document_type": "receipt", "confidence": 0.85, "reasoning": "receipt"}'
    # Include all required receipt fields so rule-based validation doesn't fail
    extraction_json = (
        '{"merchant_name": "Coffee Shop", "total": 50.0, '
        '"transaction_date": "2024-01-15", "receipt_number": "R-001", '
        '"subtotal": 45.0, "tax": 5.0, "confidence": 0.85}'
    )
    validation_json = '{"valid": true, "errors": []}'

    mock_client = AsyncMock()
    mock_client.complete = AsyncMock(side_effect=[
        classification_json,
        extraction_json,
        validation_json,
    ])

    from app.models.schemas import AgentName
    with patch("app.agents.classification.get_client", return_value=mock_client), \
         patch("app.agents.extraction.get_client", return_value=mock_client), \
         patch("app.agents.validation.get_client", return_value=mock_client), \
         patch("app.services.event_bus.publish_event", new_callable=AsyncMock):

        pipeline = DocumentPipeline()
        result_ctx = await pipeline.run(ctx, start_from=AgentName.CLASSIFICATION)

    assert result_ctx.document_type == DocumentType.RECEIPT
    assert result_ctx.status == JobStatus.COMPLETED
    # Intake and OCR were skipped — no trace entries for them
    trace_agents = [t.agent for t in result_ctx.agent_trace]
    assert AgentName.INTAKE not in trace_agents
    assert AgentName.OCR not in trace_agents
