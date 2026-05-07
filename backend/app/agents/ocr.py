from __future__ import annotations

import base64
from pathlib import Path

from app.agents.base import BaseAgent
from app.models.schemas import AgentName, AgentResult, JobContext

try:
    import pdfplumber
    _HAS_PDFPLUMBER = True
except ImportError:
    _HAS_PDFPLUMBER = False

try:
    import fitz  # PyMuPDF
    _HAS_FITZ = True
except ImportError:
    _HAS_FITZ = False

try:
    import pytesseract
    from PIL import Image
    _HAS_TESSERACT = True
except ImportError:
    _HAS_TESSERACT = False


def _render_pdf_pages(path: Path, max_pages: int = 5) -> list[str]:
    """Render PDF pages to base64 JPEG strings using PyMuPDF."""
    if not _HAS_FITZ:
        return []
    images: list[str] = []
    doc = fitz.open(str(path))
    for i, page in enumerate(doc):
        if i >= max_pages:
            break
        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
        img_bytes = pix.tobytes("jpeg")
        images.append(base64.b64encode(img_bytes).decode())
    doc.close()
    return images


class OCRAgent(BaseAgent):
    name = AgentName.OCR

    async def run(self, ctx: JobContext) -> AgentResult:
        path = Path(ctx.file_path)
        suffix = path.suffix.lower()

        if suffix == ".pdf":
            return await self._extract_pdf(ctx, path)
        else:
            return await self._extract_image(ctx, path)

    async def _extract_pdf(self, ctx: JobContext, path: Path) -> AgentResult:
        if not _HAS_PDFPLUMBER:
            return AgentResult(
                agent=self.name,
                success=False,
                errors=["pdfplumber not installed"],
            )

        page_texts: list[str] = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                page_texts.append(text.strip())

        raw_text = "\n\n".join(page_texts)

        if not raw_text.strip():
            # Scanned PDF — render pages to images for vision model
            ctx.is_scanned = True
            images = _render_pdf_pages(path)
            if not images:
                return AgentResult(
                    agent=self.name,
                    success=False,
                    errors=["Scanned PDF: no text and PyMuPDF unavailable to render pages"],
                )
            ctx.page_images = images
            return AgentResult(
                agent=self.name,
                success=True,
                output={"page_count": len(images), "mode": "vision"},
                confidence=0.75,
                notes=f"Scanned PDF — rendered {len(images)} page(s) for vision processing",
            )

        ctx.page_texts = page_texts
        ctx.raw_text = raw_text

        return AgentResult(
            agent=self.name,
            success=True,
            output={"page_count": len(page_texts), "char_count": len(raw_text)},
            confidence=1.0,
            notes=f"Extracted {len(page_texts)} pages via pdfplumber",
        )

    async def _extract_image(self, ctx: JobContext, path: Path) -> AgentResult:
        # Try Tesseract first for text
        if _HAS_TESSERACT:
            img = Image.open(str(path))
            text = pytesseract.image_to_string(img)
            if text.strip():
                ctx.raw_text = text.strip()
                ctx.page_texts = [text.strip()]
                return AgentResult(
                    agent=self.name,
                    success=True,
                    output={"char_count": len(text)},
                    confidence=0.85,
                    notes="Extracted via Tesseract OCR",
                )

        # Fall back to rendering the image directly for vision model
        img_bytes = path.read_bytes()
        ctx.is_scanned = True
        ctx.page_images = [base64.b64encode(img_bytes).decode()]

        return AgentResult(
            agent=self.name,
            success=True,
            output={"mode": "vision"},
            confidence=0.75,
            notes="Image file prepared for vision model processing",
        )
