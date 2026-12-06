import httpx

from app.config import settings
from app.schemas.chat import SourceChunk, SupportSuggestion

# instrukcja systemowa wysylana do modelu jezykowego
INSTRUKCJA_SYSTEMOWA = (
    "Jesteś OfficePulse AI - lokalnym asystentem wiedzy w firmie IT. "
    "Odpowiadaj wyłącznie na podstawie podanych niżej fragmentów z bazy wiedzy oraz danych systemowych "
    "(dokumentów, zgłoszeń wsparcia i listy pracowników). "
    "Zwracaj uwagę na tytuły dokumentów i nazwy źródeł podane w nagłówkach fragmentów. "
    "Jeśli w podanych materiałach nie ma odpowiedzi, napisz o tym wprost. "
    "Pisz krótko, konkretnie i po polsku."
)


# dobieramy odpowiedni dzial wsparcia na podstawie slow kluczowych z pytania (przypadek uzycia nr 4)
def infer_support_team(query: str) -> SupportSuggestion:
    pytanie = query.lower()

    slowa_devops = ["k8s", "kubernetes", "docker", "ci/cd", "pipeline", "deploy", "mikrousług"]
    slowa_hr = ["urlop", "umowa", "onboarding", "benefity", "kadry", "hr", "wynagrodz"]
    slowa_helpdesk = ["vpn", "hasło", "konto", "laptop", "dostęp", "uprawnienia", "jira", "slack"]

    wybrany_zespol = "IT Helpdesk"

    for slowo in slowa_devops:
        if slowo in pytanie:
            wybrany_zespol = "Zespół DevOps / Platform"
            break

    if wybrany_zespol == "IT Helpdesk":
        for slowo in slowa_hr:
            if slowo in pytanie:
                wybrany_zespol = "Dział HR / People Ops"
                break

    if wybrany_zespol == "IT Helpdesk":
        for slowo in slowa_helpdesk:
            if slowo in pytanie:
                wybrany_zespol = "IT Helpdesk / SysAdmin"
                break

    opis = (
        "Nie znaleziono odpowiedzi w bazie wiedzy. "
        f"Skontaktuj się z działem: {wybrany_zespol} lub utwórz zgłoszenie."
    )

    return SupportSuggestion(
        recommended_team=wybrany_zespol,
        reason=opis,
        can_create_ticket=True,
    )


# sklejamy znalezione fragmenty dokumentow i pytanie uzytkownika w jeden tekst dla modelu LLM
def build_rag_prompt(query: str, chunks: list[SourceChunk]) -> str:
    fragmenty_tekst = []
    numer = 1
    for c in chunks:
        opis_fragmentu = f"[{numer}] Dokument: {c.document_title} (źródło: {c.source_path})\n{c.content}"
        fragmenty_tekst.append(opis_fragmentu)
        numer += 1

    polaczony_kontekst = "\n\n---\n\n".join(fragmenty_tekst)
    prompt = (
        f"Fragmenty dokumentacji firmowej:\n{polaczony_kontekst}\n\n"
        f"Pytanie użytkownika: {query}\n\n"
        "Odpowiedz na pytanie korzystając z powyższych fragmentów:"
    )
    return prompt


# wysylamy prompt do lokalnego modelu Ollama, a jesli nie dziala to zwracamy same fragmenty z bazy
async def generate_answer(query: str, chunks: list[SourceChunk]) -> tuple[str, str]:
    prompt = build_rag_prompt(query, chunks)

    if settings.ollama_base_url and settings.ollama_base_url.lower() != "disabled":
        try:
            limit_czasu = httpx.Timeout(90.0, connect=1.5)
            async with httpx.AsyncClient(timeout=limit_czasu) as client:
                odpowiedz = await client.post(
                    f"{settings.ollama_base_url}/api/chat",
                    json={
                        "model": settings.ollama_chat_model,
                        "messages": [
                            {"role": "system", "content": INSTRUKCJA_SYSTEMOWA},
                            {"role": "user", "content": prompt},
                        ],
                        "stream": False,
                    },
                )
                if odpowiedz.status_code == 200:
                    dane = odpowiedz.json()
                    wiadomosc = dane.get("message", {})
                    tresc = wiadomosc.get("content", "").strip()
                    if tresc != "":
                        return tresc, "ollama"
        except Exception:
            pass

    # odpowiedz zapasowa gdy serwer Ollama jest wylaczony
    pierwszy = chunks[0]
    wypisane = []
    for c in chunks[:3]:
        wypisane.append(f"- {c.document_title} ({c.source_path}):\n{c.content}")

    tekst_zapasowy = (
        f"Na podstawie źródła „{pierwszy.document_title}”:\n\n"
        + "\n\n".join(wypisane)
        + "\n\n(Serwer Ollama jest niedostępny - wyświetlono dopasowane informacje bezpośrednio z bazy danych.)"
    )
    return tekst_zapasowy, "fallback"


# sprawdzamy czy serwer Ollama odpowiada i jakie ma pobrane modele
async def check_ollama_health() -> tuple[str, str]:
    if not settings.ollama_base_url or settings.ollama_base_url.lower() == "disabled":
        return "offline", "Ollama wyłączone w konfiguracji"

    try:
        limit_czasu = httpx.Timeout(2.5, connect=0.8)
        async with httpx.AsyncClient(timeout=limit_czasu) as client:
            odpowiedz = await client.get(f"{settings.ollama_base_url}/api/tags")
            if odpowiedz.status_code == 200:
                dane = odpowiedz.json()
                modele = []
                for m in dane.get("models", []):
                    if "name" in m:
                        modele.append(m["name"])
                if len(modele) > 0:
                    return "ok", "Dostępny (modele: " + ", ".join(modele) + ")"
                return "ok", "Dostępny (brak pobranych modeli)"
            return "degraded", f"Kod HTTP {odpowiedz.status_code}"
    except Exception:
        return "offline", "Brak połączenia z serwerem Ollama"
