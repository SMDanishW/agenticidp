from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch
from app.agents.ocr import OCRAgent
from app.models.schemas import JobContext


@pytest.mark.asyncio
async def test_ocr_extracts_text(tmp_path):
    path = tmp_path / "doc.pdf"
    path.write_bytes(b"dummy")

    ctx = JobContext(file_path=str(path), file_name="doc.pdf", mime_type="application/pdf")

    mock_page = MagicMock()
    mock_page.extract_text.return_value = "Invoice #123\nTotal: $500"
    mock_pdf = MagicMock()
    mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
    mock_pdf.__exit__ = MagicMock(return_value=False)
    mock_pdf.pages = [mock_page]

    with patch("app.agents.ocr._HAS_PDFPLUMBER", True), \
         patch("pdfplumber.open", return_value=mock_pdf):
        agent = OCRAgent()
        ctx, result = await agent.execute(ctx)

    assert result.success
    assert ctx.raw_text is not None
    assert "Invoice" in ctx.raw_text


@pytest.mark.asyncio
async def test_ocr_scanned_pdf_renders_images(tmp_path):
    path = tmp_path / "scan.pdf"
    path.write_bytes(b"dummy")

    ctx = JobContext(file_path=str(path), file_name="scan.pdf", mime_type="application/pdf")

    mock_page = MagicMock()
    mock_page.extract_text.return_value = ""  # no selectable text
    mock_pdf = MagicMock()
    mock_pdf.__enter__ = MagicMock(return_value=mock_pdf)
    mock_pdf.__exit__ = MagicMock(return_value=False)
    mock_pdf.pages = [mock_page]

    mock_pix = MagicMock()
    mock_pix.tobytes.return_value = b"\xff\xd8\xff"  # minimal JPEG bytes
    mock_fitz_page = MagicMock()
    mock_fitz_page.get_pixmap.return_value = mock_pix
    mock_doc = MagicMock()
    mock_doc.__iter__ = MagicMock(return_value=iter([mock_fitz_page]))
    mock_doc.close = MagicMock()

    with patch("app.agents.ocr._HAS_PDFPLUMBER", True), \
         patch("app.agents.ocr._HAS_FITZ", True), \
         patch("pdfplumber.open", return_value=mock_pdf), \
         patch("fitz.open", return_value=mock_doc):
        agent = OCRAgent()
        ctx, result = await agent.execute(ctx)

    assert result.success
    assert ctx.is_scanned
    assert len(ctx.page_images) == 1
