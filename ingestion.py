"""Document loading and chunking for the company knowledge base.

Supports plain text, Markdown, PDF, and DOCX. Files are parsed into raw text,
then split into overlapping, sentence-aware chunks suitable for embedding.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from config import settings

# File extensions we know how to parse.
SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".pdf", ".docx"}


class UnsupportedFileType(ValueError):
    """Raised when a file extension is not supported."""


@dataclass
class ParsedDocument:
    """A document parsed into plain text plus its chunks."""

    text: str
    chunks: list[str] = field(default_factory=list)


def extract_text(filename: str, data: bytes) -> str:
    """Extract plain text from raw file bytes based on the file extension.

    Args:
        filename: Original filename (used to detect the type).
        data: Raw file bytes.

    Returns:
        Extracted plain text.

    Raises:
        UnsupportedFileType: If the extension is not supported.
    """
    ext = Path(filename).suffix.lower()

    if ext in {".txt", ".md", ".markdown"}:
        return data.decode("utf-8", errors="replace")

    if ext == ".pdf":
        return _extract_pdf(data)

    if ext == ".docx":
        return _extract_docx(data)

    raise UnsupportedFileType(
        f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}"
    )


def _extract_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("pypdf is required to parse PDF files") from exc

    import io

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text)
    return "\n\n".join(pages)


def _extract_docx(data: bytes) -> str:
    try:
        import docx
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise RuntimeError("python-docx is required to parse DOCX files") from exc

    import io

    document = docx.Document(io.BytesIO(data))
    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)


def normalize_text(text: str) -> str:
    """Collapse excessive whitespace while preserving paragraph breaks."""
    # Normalize line endings.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse 3+ newlines into a paragraph break.
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Strip trailing spaces on each line.
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    return text.strip()


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    """Split text into overlapping chunks on natural boundaries.

    The splitter prefers paragraph boundaries, then sentence boundaries, so
    chunks stay semantically coherent. Overlap preserves context across the
    boundary so retrieval does not lose information split across two chunks.

    Args:
        text: The full document text.
        chunk_size: Target characters per chunk (defaults to settings).
        overlap: Characters of overlap between consecutive chunks.

    Returns:
        List of chunk strings.
    """
    chunk_size = chunk_size or settings.chunk_size
    overlap = overlap if overlap is not None else settings.chunk_overlap
    text = normalize_text(text)

    if not text:
        return []

    if len(text) <= chunk_size:
        return [text]

    # Split into paragraphs, then group paragraphs up to chunk_size.
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        # A single paragraph larger than chunk_size gets sentence-split.
        if len(para) > chunk_size:
            if current:
                chunks.append(current.strip())
                current = ""
            chunks.extend(_split_long_paragraph(para, chunk_size))
            continue

        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}" if current else para
        else:
            if current:
                chunks.append(current.strip())
            current = para

    if current.strip():
        chunks.append(current.strip())

    return _apply_overlap(chunks, overlap)


def _split_long_paragraph(paragraph: str, chunk_size: int) -> list[str]:
    """Split an oversized paragraph on sentence boundaries."""
    sentences = re.split(r"(?<=[.!?])\s+", paragraph)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > chunk_size:
            # Hard wrap a very long sentence.
            if current:
                chunks.append(current.strip())
                current = ""
            for i in range(0, len(sentence), chunk_size):
                chunks.append(sentence[i : i + chunk_size].strip())
            continue
        if len(current) + len(sentence) + 1 <= chunk_size:
            current = f"{current} {sentence}" if current else sentence
        else:
            chunks.append(current.strip())
            current = sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


def _apply_overlap(chunks: list[str], overlap: int) -> list[str]:
    """Prepend a tail of the previous chunk to each chunk for context overlap."""
    if overlap <= 0 or len(chunks) <= 1:
        return chunks

    overlapped: list[str] = [chunks[0]]
    for i in range(1, len(chunks)):
        prev_tail = chunks[i - 1][-overlap:]
        overlapped.append(f"{prev_tail} {chunks[i]}".strip())
    return overlapped


def parse_and_chunk(filename: str, data: bytes) -> ParsedDocument:
    """Parse raw bytes into text and chunks in one call."""
    text = normalize_text(extract_text(filename, data))
    return ParsedDocument(text=text, chunks=chunk_text(text))
