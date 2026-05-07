from __future__ import annotations

from pathlib import Path

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, DocumentType, JobContext, ValidationError
from app.services.openrouter import get_client
from app.utils import parse_llm_json
import json

PROMPT_PATH = Path(__file__).parent.parent.parent.parent / "prompts" / "validation.txt"

# Minimum required fields per document type
REQUIRED_FIELDS: dict[DocumentType, list[str]] = {
    DocumentType.INVOICE: ["invoice_number", "vendor_name", "total"],
    DocumentType.RECEIPT: ["merchant_name", "total", "transaction_date"],
    DocumentType.MEDICAL_REPORT: ["patient_name", "diagnosis", "report_date"],
    DocumentType.INSURANCE_FORM: ["policy_number", "policyholder_name", "coverage_type"],
    DocumentType.CONTRACT: ["parties", "effective_date"],
    DocumentType.UNKNOWN: [],
}


def _load_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text()
    return (
        "You are a document validation expert.\n"
        "Review the extracted data for a {doc_type} document and check for:\n"
        "- Mathematical inconsistencies (e.g. line items don't sum to total)\n"
        "- Logically impossible values (e.g. negative totals, future birthdates)\n"
        "- Format errors (e.g. malformed dates, invalid codes)\n"
        "- Suspicious or contradictory data\n\n"
        "Return a JSON object with keys:\n"
        "  valid (bool), confidence (float 0-1),\n"
        "  errors (list of: field, issue, severity ['error'|'warning'])\n"
        "Return only valid JSON, no markdown fences.\n\n"
        "Extracted data:\n{data}"
    )


class ValidationAgent(BaseAgent):
    name = AgentName.VALIDATION

    async def run(self, ctx: JobContext) -> AgentResult:
        if not ctx.extracted_fields:
            return AgentResult(
                agent=self.name,
                success=False,
                errors=["No extracted fields to validate"],
            )

        # Rule-based required field check
        missing = self._check_required_fields(ctx)

        # LLM-based semantic validation
        llm_errors, llm_confidence = await self._llm_validate(ctx)

        all_errors = missing + llm_errors
        ctx.validation_errors = all_errors

        passed = len([e for e in all_errors if e.severity == "error"]) == 0

        return AgentResult(
            agent=self.name,
            success=passed,
            confidence=llm_confidence,
            output={"valid": passed, "error_count": len(all_errors)},
            errors=[f"{e.field}: {e.issue}" for e in all_errors],
            notes=f"Validation {'passed' if passed else 'failed'} with {len(all_errors)} issues",
        )

    def _check_required_fields(self, ctx: JobContext) -> list[ValidationError]:
        required = REQUIRED_FIELDS.get(ctx.document_type, [])
        errors = []
        for field in required:
            if not ctx.extracted_fields.get(field):
                errors.append(ValidationError(
                    field=field,
                    issue="Required field is missing or null",
                    severity="error",
                ))
        return errors

    async def _llm_validate(self, ctx: JobContext) -> tuple[list[ValidationError], float]:
        prompt = _load_prompt().format(
            doc_type=ctx.document_type.value,
            data=json.dumps(ctx.extracted_fields, indent=2)[:3000],
        )
        client = get_client()
        raw = await client.complete(
            task="validation",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=512,
            temperature=0.0,
        )

        try:
            data = parse_llm_json(raw)
        except Exception:
            # LLM validation failed to parse — don't block the pipeline
            return [], 0.5

        confidence = float(data.get("confidence", 0.5))
        raw_errors = data.get("errors", [])

        errors = [
            ValidationError(
                field=e.get("field", "unknown"),
                issue=e.get("issue", ""),
                severity=e.get("severity", "error"),
            )
            for e in raw_errors
            if isinstance(e, dict)
        ]
        return errors, confidence
