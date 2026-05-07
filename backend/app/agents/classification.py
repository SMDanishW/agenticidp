from __future__ import annotations

from pathlib import Path

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, DocumentType, JobContext
from app.services.openrouter import get_client
from app.utils import parse_llm_json

PROMPT_PATH = Path(__file__).parent.parent.parent.parent / "prompts" / "classification.txt"


def _load_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text()
    return (
        "You are a document classification expert. "
        "Given the following document text, identify the document type.\n"
        "Return a JSON object with keys: document_type (one of: invoice, medical_report, "
        "insurance_form, contract, receipt, unknown), confidence (float 0-1), reasoning (string).\n"
        "Return only valid JSON, no markdown fences.\n\nDocument text:\n{text}"
    )


class ClassificationAgent(BaseAgent):
    name = AgentName.CLASSIFICATION

    async def run(self, ctx: JobContext) -> AgentResult:
        client = get_client()

        if not ctx.raw_text:
            if not ctx.page_images:
                return AgentResult(
                    agent=self.name,
                    success=False,
                    errors=["No text or images available for classification"],
                )
            vision_prompt = (
                "You are a document classification expert. "
                "Look at this document image and identify the document type.\n"
                "Return a JSON object with keys: document_type (one of: invoice, medical_report, "
                "insurance_form, contract, receipt, unknown), confidence (float 0-1), reasoning (string).\n"
                "Return only valid JSON, no markdown fences."
            )
            raw = await client.complete_with_image(
                task="vision",
                prompt=vision_prompt,
                image_base64=ctx.page_images,
                max_tokens=256,
            )
        else:
            prompt = _load_prompt().format(text=ctx.raw_text[:4000])
            raw = await client.complete(
                task="classification",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=256,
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

        doc_type_str = data.get("document_type", "unknown")
        confidence = float(data.get("confidence", 0.0))
        reasoning = data.get("reasoning", "")

        try:
            doc_type = DocumentType(doc_type_str)
        except ValueError:
            doc_type = DocumentType.UNKNOWN

        ctx.document_type = doc_type

        return AgentResult(
            agent=self.name,
            success=True,
            confidence=confidence,
            output={"document_type": doc_type, "reasoning": reasoning},
            notes=f"Classified as {doc_type} (confidence={confidence:.2f})",
        )
