"""Extract textual context from uploaded attachments (PDF, images)."""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass

try:
    import pdfplumber
except ImportError:  # pragma: no cover
    pdfplumber = None  # type: ignore[assignment]

from src.core.exceptions import ValidationError

_PDF_TYPES = {"application/pdf"}
_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"}


@dataclass
class ParsedAttachment:
    filename: str
    content_type: str
    # Text extracted directly (PDFs) — included verbatim in the prompt.
    extracted_text: str | None = None
    # For images: base64 payload to pass to a vision-capable model.
    image_base64: str | None = None


def parse_pdf(data: bytes, filename: str) -> ParsedAttachment:
    if pdfplumber is None:  # pragma: no cover
        raise ValidationError("PDF parsing is unavailable (pdfplumber not installed).")
    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(page_text)
    return ParsedAttachment(
        filename=filename,
        content_type="application/pdf",
        extracted_text="\n\n".join(text_parts).strip() or "(no extractable text)",
    )


def parse_image(data: bytes, filename: str, content_type: str) -> ParsedAttachment:
    return ParsedAttachment(
        filename=filename,
        content_type=content_type,
        image_base64=base64.b64encode(data).decode("ascii"),
    )


def parse_attachment(data: bytes, filename: str, content_type: str) -> ParsedAttachment:
    """Dispatch to the correct parser based on ``content_type``."""

    content_type = content_type.lower()
    if content_type in _PDF_TYPES:
        return parse_pdf(data, filename)
    if content_type in _IMAGE_TYPES:
        return parse_image(data, filename, content_type)
    raise ValidationError(
        f"Unsupported attachment type: {content_type}",
        details={"supported": sorted(_PDF_TYPES | _IMAGE_TYPES)},
    )
