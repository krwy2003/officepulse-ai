import io
import re
from pypdf import PdfReader


def extract_text_from_file(content_bytes: bytes, filename: str) -> str:
    """Extract plain text from Markdown, TXT, or PDF files."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages).strip()
    return content_bytes.decode("utf-8", errors="replace").strip()


def chunk_text(text: str, chunk_size: int = 550, overlap: int = 80) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph/newline boundaries."""
    normalized = re.sub(r"\r\n", "\n", text).strip()
    if not normalized:
        return []

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", normalized) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(current) + len(para) + 2 <= chunk_size:
            current = f"{current}\n\n{para}".strip() if current else para
        else:
            if current:
                chunks.append(current)
                tail = current[-overlap:] if overlap > 0 and len(current) > overlap else ""
            else:
                tail = ""

            if len(para) <= chunk_size:
                current = f"{tail}\n{para}".strip() if tail else para
            else:
                # Split oversized paragraph by words
                words = para.split()
                buf = tail
                for word in words:
                    if len(buf) + len(word) + 1 <= chunk_size:
                        buf = f"{buf} {word}".strip()
                    else:
                        if buf:
                            chunks.append(buf)
                        buf = f"{buf[-overlap:]} {word}".strip() if overlap > 0 else word
                current = buf

    if current:
        chunks.append(current)

    return chunks
