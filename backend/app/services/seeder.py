from pathlib import Path

from app.config import settings
from app.dependencies import store
from app.services.chunking import chunk_text, extract_text_from_file
from app.services.embeddings import get_embedding


async def seed_initial_documents() -> None:
    """Ensure DB schema/users/tickets exist and index bundled seed documents if empty."""
    try:
        store.ensure_schema_and_seed()
        existing = store.list_documents()
        if existing:
            return
    except Exception:
        return

    seed_dir = Path(settings.seed_docs_dir)
    if not seed_dir.exists():
        local_seed = Path(__file__).resolve().parents[2] / "seed_docs"
        seed_dir = local_seed if local_seed.exists() else seed_dir

    if not seed_dir.exists():
        return

    for file_path in sorted(seed_dir.glob("*.md")):
        raw = file_path.read_bytes()
        text = extract_text_from_file(raw, file_path.name)
        chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            continue
        pairs = [(c, await get_embedding(c)) for c in chunks]
        first_line = text.splitlines()[0].lstrip("# ").strip() if text else file_path.stem
        store.create_document(
            title=first_line or file_path.stem,
            filename=file_path.name,
            author="OfficePulse Seed",
            source_path=f"seed_docs/{file_path.name}",
            content_type="text/markdown",
            raw_content=text,
            chunks_with_embeddings=pairs,
        )
