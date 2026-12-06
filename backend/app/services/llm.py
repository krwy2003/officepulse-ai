import httpx
from app.config import settings
from app.schemas import SourceChunk, SupportSuggestion


SYSTEM_PROMPT = (
    "Jesteś OfficePulse AI — lokalnym asystentem wiedzy dla firmy IT/Tech. "
    "Odpowiadaj wyłącznie na podstawie dostarczonych fragmentów dokumentacji firmowej. "
    "Jeśli w kontekście brakuje informacji potrzebnych do odpowiedzi, napisz to wprost i nie zmyślaj. "
    "Odpowiadaj zwięźle, konkretnie i po polsku, podając kroki lub listy tam, gdzie to pomocne."
)


def infer_support_team(query: str) -> SupportSuggestion:
    """Recommend the right support team when knowledge is missing (Use Case 4)."""
    q = query.lower()
    if any(k in q for k in ("k8s", "kubernetes", "docker", "ci/cd", "pipeline", "deploy", "mikrousług")):
        team = "Zespół DevOps / Platform"
    elif any(k in q for k in ("urlop", "umowa", "onboarding", "benefity", "kadry", "hr", "wynagrodz")):
        team = "Dział HR / People Ops"
    elif any(k in q for k in ("vpn", "hasło", "konto", "laptop", "dostęp", "uprawnienia", "jira", "slack")):
        team = "IT Helpdesk / SysAdmin"
    else:
        team = "IT Helpdesk"

    return SupportSuggestion(
        recommended_team=team,
        reason=(
            "Nie znaleziono wystarczających informacji w bazie wiedzy OfficePulse AI. "
            f"Zalecamy kontakt z zespołem: {team} lub utworzenie zgłoszenia (ticketu)."
        ),
        can_create_ticket=True,
    )


def build_rag_prompt(query: str, chunks: list[SourceChunk]) -> str:
    context_blocks = []
    for i, c in enumerate(chunks, start=1):
        context_blocks.append(
            f"[{i}] Dokument: {c.document_title} (autor: {c.author}, źródło: {c.source_path})\n{c.content}"
        )
    context = "\n\n---\n\n".join(context_blocks)
    return (
        f"Kontekst z bazy wiedzy:\n{context}\n\n"
        f"Pytanie pracownika: {query}\n\n"
        "Udziel odpowiedzi na podstawie powyższego kontekstu:"
    )


async def generate_answer(query: str, chunks: list[SourceChunk]) -> tuple[str, str]:
    """Call local Ollama LLM with RAG context; fall back to structured synthesis if Ollama is offline."""
    prompt = build_rag_prompt(query, chunks)

    if settings.ollama_base_url and settings.ollama_base_url.lower() != "disabled":
        try:
            timeout = httpx.Timeout(90.0, connect=1.5)
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{settings.ollama_base_url}/api/chat",
                    json={
                        "model": settings.ollama_chat_model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ],
                        "stream": False,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    content = (data.get("message") or {}).get("content", "").strip()
                    if content:
                        return content, "ollama"
        except Exception:
            pass

    # Graceful offline fallback so the MVP remains testable without a running Ollama model
    top = chunks[0]
    snippets = "\n\n".join(
        f"• **{c.document_title}** (`{c.source_path}`):\n{c.content}"
        for c in chunks[:2]
    )
    fallback_text = (
        f"Na podstawie dokumentacji firmowej (**{top.document_title}**):\n\n"
        f"{snippets}\n\n"
        "_Uwaga: lokalny serwer Ollama jest obecnie niedostępny — wyświetlono dopasowane fragmenty bezpośrednio z bazy wektorowej._"
    )
    return fallback_text, "fallback"


async def check_ollama_health() -> tuple[str, str]:
    if not settings.ollama_base_url or settings.ollama_base_url.lower() == "disabled":
        return "offline", "Ollama wyłączone w konfiguracji (tryb fallback)"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.5, connect=0.8)) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            if resp.status_code == 200:
                models = [m.get("name") for m in resp.json().get("models", [])]
                detail = f"Dostępny (modele: {', '.join(models)})" if models else "Dostępny (brak pobranych modeli)"
                return "ok", detail
            return "degraded", f"HTTP {resp.status_code}"
    except Exception as exc:
        return "offline", f"Brak połączenia z Ollama ({type(exc).__name__})"
