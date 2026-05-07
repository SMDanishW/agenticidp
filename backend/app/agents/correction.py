from __future__ import annotations

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, JobContext
from app.services.openrouter import get_client
from app.utils import parse_llm_json


# Strategies cycle through as retry count increases
STRATEGIES = ["targeted_reextraction", "visual_model", "page_context"]


class CorrectionAgent(BaseAgent):
    name = AgentName.CORRECTION

    async def run(self, ctx: JobContext) -> AgentResult:
        strategy = STRATEGIES[min(ctx.retry_count, len(STRATEGIES) - 1)]
        ctx.correction_strategy = strategy

        if strategy == "targeted_reextraction":
            return await self._targeted_reextraction(ctx)
        elif strategy == "visual_model":
            return await self._visual_model_reextraction(ctx)
        else:
            return await self._page_context_reextraction(ctx)

    async def _targeted_reextraction(self, ctx: JobContext) -> AgentResult:
        """Re-extract only the fields that failed validation."""
        failed_fields = [e.field for e in ctx.validation_errors if e.severity == "error"]
        if not failed_fields:
            return AgentResult(
                agent=self.name,
                success=True,
                notes="No error-level validation failures to correct",
            )

        client = get_client()

        if not ctx.raw_text:
            if not ctx.page_images:
                return AgentResult(
                    agent=self.name,
                    success=False,
                    errors=["No text or images available for correction"],
                )
            vision_prompt = (
                f"The following fields from a {ctx.document_type.value} document failed validation:\n"
                f"{failed_fields}\n\n"
                f"Look at this document image and re-extract only these fields. "
                f"Return a JSON object with just those fields plus 'confidence' (float 0-1).\n"
                f"Return only valid JSON, no markdown fences."
            )
            raw = await client.complete_with_image(
                task="vision",
                prompt=vision_prompt,
                image_base64=ctx.page_images,
                max_tokens=512,
            )
        else:
            prompt = (
                f"The following fields from a {ctx.document_type.value} document failed validation:\n"
                f"{failed_fields}\n\n"
                f"Re-extract only these fields from the document text below. "
                f"Return a JSON object with just those fields plus 'confidence' (float 0-1).\n"
                f"Return only valid JSON.\n\nDocument text:\n{ctx.raw_text[:5000]}"
            )
            raw = await client.complete(
                task="reasoning",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=512,
                temperature=0.0,
            )

        try:
            data = parse_llm_json(raw)
        except Exception:
            return AgentResult(
                agent=self.name,
                success=False,
                errors=[f"Correction LLM returned non-JSON: {raw[:200]}"],
            )

        confidence = float(data.pop("confidence", 0.6))
        # Merge corrected fields back into context
        ctx.extracted_fields.update(data)

        return AgentResult(
            agent=self.name,
            success=True,
            confidence=confidence,
            output={"corrected_fields": list(data.keys())},
            notes=f"Targeted re-extraction corrected {len(data)} fields",
        )

    async def _visual_model_reextraction(self, ctx: JobContext) -> AgentResult:
        """Switch to visual model for the full extraction (forces vision task routing)."""
        ctx.is_scanned = True  # forces ExtractionAgent to use vision model on next pass

        return AgentResult(
            agent=self.name,
            success=True,
            notes="Switched strategy to visual model — next extraction pass will use vision LLM",
            output={"strategy": "visual_model"},
        )

    async def _page_context_reextraction(self, ctx: JobContext) -> AgentResult:
        """Re-extract using expanded per-page context."""
        failed_fields = [e.field for e in ctx.validation_errors if e.severity == "error"]
        client = get_client()

        if not ctx.raw_text and not ctx.page_texts:
            if not ctx.page_images:
                return AgentResult(
                    agent=self.name,
                    success=False,
                    errors=["No text or images available for page-context correction"],
                )
            vision_prompt = (
                f"Extract the following fields from this {ctx.document_type.value} document image.\n"
                f"Fields needed: {failed_fields}\n"
                f"Return a JSON object with those fields plus 'confidence' (float 0-1).\n"
                f"Return only valid JSON, no markdown fences."
            )
            raw = await client.complete_with_image(
                task="vision",
                prompt=vision_prompt,
                image_base64=ctx.page_images,
                max_tokens=512,
            )
        else:
            pages_text = "\n\n---PAGE BREAK---\n\n".join(ctx.page_texts) if ctx.page_texts else ctx.raw_text or ""
            prompt = (
                f"Extract the following fields from this {ctx.document_type.value} document. "
                f"The document has been split into pages to give you full context.\n"
                f"Fields needed: {failed_fields}\n"
                f"Return a JSON object with those fields plus 'confidence' (float 0-1).\n"
                f"Return only valid JSON.\n\nFull document:\n{pages_text[:8000]}"
            )
            raw = await client.complete(
                task="reasoning",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=512,
                temperature=0.0,
            )

        try:
            data = parse_llm_json(raw)
        except Exception:
            return AgentResult(
                agent=self.name,
                success=False,
                errors=[f"Page-context correction returned non-JSON: {raw[:200]}"],
            )

        confidence = float(data.pop("confidence", 0.55))
        ctx.extracted_fields.update(data)

        return AgentResult(
            agent=self.name,
            success=True,
            confidence=confidence,
            output={"corrected_fields": list(data.keys())},
            notes=f"Page-context re-extraction corrected {len(data)} fields",
        )
