from __future__ import annotations

from pathlib import Path

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, DocumentType, JobContext
from app.services.openrouter import get_client
from app.utils import parse_llm_json

PROMPT_PATH = Path(__file__).parent.parent.parent.parent / "prompts" / "extraction.txt"

# Schema definitions per document type
SCHEMAS: dict[DocumentType, str] = {
    DocumentType.INVOICE: (
        "invoice_number, vendor_name, vendor_address, customer_name, customer_address, "
        "issue_date, due_date, line_items (list of: description, quantity, unit_price, total), "
        "subtotal, tax, total, currency, payment_terms"
    ),
    DocumentType.RECEIPT: (
        "merchant_name, merchant_address, transaction_date, items (list of: name, quantity, price), "
        "subtotal, tax, total, payment_method, receipt_number"
    ),
    DocumentType.MEDICAL_REPORT: (
        "patient_name, patient_dob, patient_id, physician_name, report_date, "
        "diagnosis, findings, medications (list), lab_results (dict), recommendations"
    ),
    DocumentType.INSURANCE_FORM: (
        "policy_number, policyholder_name, insurer_name, coverage_type, "
        "effective_date, expiry_date, premium_amount, deductible, beneficiaries (list)"
    ),
    DocumentType.CONTRACT: (
        "parties (list of: name, role), effective_date, expiry_date, "
        "governing_law, key_obligations (list), payment_terms, termination_conditions"
    ),
    DocumentType.UNKNOWN: "all identifiable fields",
}


def _load_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text()
    return (
        "You are a structured data extraction expert.\n"
        "Extract the following fields from the document text: {schema}\n"
        "Return a JSON object with the extracted fields and a top-level 'confidence' key (float 0-1).\n"
        "For missing fields, use null. Return only valid JSON, no markdown fences.\n\n"
        "Document type: {doc_type}\nDocument text:\n{text}"
    )


class ExtractionAgent(BaseAgent):
    name = AgentName.EXTRACTION

    async def run(self, ctx: JobContext) -> AgentResult:
        schema = SCHEMAS.get(ctx.document_type, SCHEMAS[DocumentType.UNKNOWN])
        client = get_client()

        if not ctx.raw_text:
            if not ctx.page_images:
                return AgentResult(
                    agent=self.name,
                    success=False,
                    errors=["No text or images available for extraction"],
                )
            vision_prompt = (
                f"You are a structured data extraction expert.\n"
                f"Document type: {ctx.document_type.value}\n"
                f"Extract the following fields from this document image: {schema}\n"
                f"Return a JSON object with the extracted fields and a top-level 'confidence' key (float 0-1).\n"
                f"For missing fields, use null. Return only valid JSON, no markdown fences."
            )
            raw = await client.complete_with_image(
                task="vision",
                prompt=vision_prompt,
                image_base64=ctx.page_images,
                max_tokens=2048,
            )
        else:
            prompt = _load_prompt().format(
                schema=schema,
                doc_type=ctx.document_type.value,
                text=ctx.raw_text[:6000],
            )
            # Use visual model on retry for scanned docs
            task = "extraction"
            if ctx.is_scanned or ctx.retry_count > 0:
                task = "vision"
            raw = await client.complete(
                task=task,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=2048,
                temperature=0.0,
            )

        try:
            data = parse_llm_json(raw)
        except Exception:
            return AgentResult(
                agent=self.name,
                success=False,
                errors=[f"LLM returned non-JSON: {raw[:200]}"],
            )

        confidence = float(data.pop("confidence", 0.75))
        ctx.extracted_fields = data

        return AgentResult(
            agent=self.name,
            success=True,
            confidence=confidence,
            output=data,
            notes=f"Extracted {len(data)} fields (confidence={confidence:.2f})",
        )
