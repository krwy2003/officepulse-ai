import hashlib
import math
import re
import unicodedata
import httpx

from app.config import settings


def _normalize_text(text: str) -> str:
    """Lowercase and strip diacritics for resilient Polish/English token matching."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _fit_dimension(vec: list[float], dim: int) -> list[float]:
    if len(vec) == dim:
        return vec
    if len(vec) > dim:
        trimmed = vec[:dim]
    else:
        trimmed = vec + [0.0] * (dim - len(vec))
    norm = math.sqrt(sum(v * v for v in trimmed)) or 1.0
    return [v / norm for v in trimmed]


def fallback_embedding(text: str, dim: int = settings.embedding_dim) -> list[float]:
    """Deterministic 384-dim L2-normalized n-gram hash embedding when Ollama is offline."""
    vec = [0.0] * dim
    norm_text = _normalize_text(text)
    words = re.findall(r"[a-z0-9_]+", norm_text)

    features: list[tuple[str, float]] = []
    for w in words:
        features.append((f"w:{w}", 2.0))
        if len(w) >= 4:
            features.append((f"stem:{w[:4]}", 1.2))
        for i in range(max(0, len(w) - 2)):
            features.append((f"c3:{w[i:i+3]}", 0.6))

    if not features:
        vec[0] = 1.0
        return vec

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


async def get_embedding(text: str) -> list[float]:
    """Generate an embedding via Ollama, falling back to local hash embeddings if offline."""
    if not settings.ollama_base_url or settings.ollama_base_url.lower() == "disabled":
        return fallback_embedding(text, settings.embedding_dim)

    try:
        timeout = httpx.Timeout(8.0, connect=0.8)
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{settings.ollama_base_url}/api/embed",
                json={"model": settings.ollama_embed_model, "input": text},
            )
            if resp.status_code == 200:
                data = resp.json()
                embeddings = data.get("embeddings")
                if embeddings and isinstance(embeddings[0], list):
                    return _fit_dimension(embeddings[0], settings.embedding_dim)
    except Exception:
        pass

    return fallback_embedding(text, settings.embedding_dim)
