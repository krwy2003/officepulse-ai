import random
import re
import time

from app.config import settings
from app.dependencies import store
from app.schemas.chat import ChatResponse
from app.services.embeddings import get_embedding
from app.services.llm import generate_answer, infer_support_team


async def process_chat(query: str, session_id: str) -> ChatResponse:
    """Execute end-to-end RAG query: embed -> vector search -> LLM/fallback -> session & audit log."""
    started = time.perf_counter()
    query_vec = await get_embedding(query)
    candidates = store.search_chunks(query_vec, top_k=settings.top_k_chunks)
    relevant = [c for c in candidates if c.similarity >= settings.similarity_threshold]

    store.add_message(session_id, "user", query, [])

    if not relevant:
        suggestion = infer_support_team(query)
        answer = (
            "Nie znalazłem w bazie wiedzy dokumentacji odpowiadającej na Twoje pytanie.\n\n"
            f"Rekomendacja: skontaktuj się z **{suggestion.recommended_team}** "
            "lub wygeneruj zgłoszenie (ticket) bezpośrednio poniżej."
        )
        store.add_message(session_id, "assistant", answer, [])
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        top_sim = candidates[0].similarity if candidates else None
        store.log_query(session_id, query, 0, top_sim, True, elapsed_ms)
        return ChatResponse(
            session_id=session_id,
            answer=answer,
            sources=[],
            missing_knowledge=True,
            support_suggestion=suggestion,
            llm_mode="none",
        )

    answer, llm_mode = await generate_answer(query, relevant)
    sources_payload = [s.model_dump() for s in relevant]
    store.add_message(session_id, "assistant", answer, sources_payload)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    store.log_query(session_id, query, len(relevant), relevant[0].similarity, llm_mode != "ollama", elapsed_ms)

    return ChatResponse(
        session_id=session_id,
        answer=answer,
        sources=relevant,
        missing_knowledge=False,
        support_suggestion=None,
        llm_mode=llm_mode,
    )


def build_random_suggestions(limit: int = 4) -> list[str]:
    """Generate a balanced random list of suggested queries from indexed documents and tickets."""
    doc_prompts: list[str] = []
    ticket_prompts: list[str] = []

    for d in store.list_documents():
        title = d.title.strip()
        if not title:
            continue
        lower = title.lower()
        if title.endswith("?"):
            doc_prompts.append(title)
        elif lower.startswith("konfiguracja "):
            doc_prompts.append(f"Jak przebiega {title[0].lower() + title[1:]}?")
        elif lower.startswith(("procedura ", "instrukcja ")):
            doc_prompts.append(f"Jak wygląda {title[0].lower() + title[1:]}?")
        elif lower.startswith("struktura "):
            doc_prompts.append(f"Jaka jest {title[0].lower() + title[1:]}?")
        else:
            doc_prompts.append(f"Jakie informacje zawiera dokument „{title}”?")

        detail = store.get_document(d.id)
        if detail and detail.raw_content:
            for line in detail.raw_content.splitlines():
                m = re.match(r"^##\s+(.+)$", line.strip())
                if m:
                    heading = m.group(1).strip()
                    doc_prompts.append(f"Opisz „{heading}” ({title})")

    for t in store.list_tickets():
        raw_title = t.title.strip()
        if not raw_title:
            continue
        cleaned = re.sub(r"^brak w bazie wiedzy:\s*", "", raw_title, flags=re.IGNORECASE).strip()
        if not cleaned:
            continue
        lower = cleaned.lower()
        if cleaned.endswith("?"):
            ticket_prompts.append(cleaned)
        elif lower.startswith("brak dostępu do "):
            ticket_prompts.append(f"Jak uzyskać dostęp do {cleaned[16:].strip()}?")
        else:
            ticket_prompts.append(f"Czy w bazie wiedzy opisano temat zgłoszenia: „{cleaned}”?")

    doc_prompts = list(dict.fromkeys(doc_prompts))
    ticket_prompts = [p for p in dict.fromkeys(ticket_prompts) if p not in doc_prompts]

    random.shuffle(doc_prompts)
    random.shuffle(ticket_prompts)

    half = max(1, limit // 2)
    picked_docs = doc_prompts[:half]
    picked_tickets = ticket_prompts[: limit - len(picked_docs)]
    selected = picked_docs + picked_tickets

    if len(selected) < limit:
        leftovers = doc_prompts[len(picked_docs) :] + ticket_prompts[len(picked_tickets) :]
        random.shuffle(leftovers)
        selected.extend(leftovers[: limit - len(selected)])

    random.shuffle(selected)
    return selected[:limit]
