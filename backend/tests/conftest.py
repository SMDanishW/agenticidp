from __future__ import annotations

import pytest
from app.models.schemas import DocumentType, JobContext


@pytest.fixture
def ctx() -> JobContext:
    """Minimal in-memory JobContext for agent unit tests."""
    return JobContext(
        file_path="tests/fixtures/sample.pdf",
        file_name="sample.pdf",
        mime_type="application/pdf",
    )


@pytest.fixture
def ctx_with_text(ctx: JobContext) -> JobContext:
    ctx.raw_text = (
        "INVOICE #1234\n"
        "Vendor: Acme Corp\n"
        "Date: 2024-01-15\n"
        "Due: 2024-02-15\n"
        "Total: $1,500.00\n"
        "Currency: USD\n"
    )
    ctx.page_texts = [ctx.raw_text]
    return ctx


@pytest.fixture
def ctx_classified(ctx_with_text: JobContext) -> JobContext:
    ctx_with_text.document_type = DocumentType.INVOICE
    return ctx_with_text


@pytest.fixture
def ctx_extracted(ctx_classified: JobContext) -> JobContext:
    ctx_classified.extracted_fields = {
        "invoice_number": "1234",
        "vendor_name": "Acme Corp",
        "issue_date": "2024-01-15",
        "due_date": "2024-02-15",
        "total": 1500.00,
        "currency": "USD",
    }
    return ctx_classified
