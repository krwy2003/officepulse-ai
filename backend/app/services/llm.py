from typing import Optional
import re
import httpx

from app.config import settings
from app.schemas.chat import ChatMessageInfo, SourceChunk, SupportSuggestion

# instrukcja dla modelu Ollama gdy korzysta z kontekstu z bazy wiedzy (bez cytowania calych plikow)
INSTRUKCJA_SYSTEMOWA_Z_BAZA = (
    "Jesteś inteligentnym asystentem AI o nazwie OfficePulse AI w firmie IT. "
    "Przeanalizuj historię rozmowy, bieżące pytanie użytkownika oraz podane niżej materiały pomocnicze z bazy wiedzy i systemu. "
    "Udziel własnej, naturalnej, krótkiej i konkretnej odpowiedzi po polsku bezpośrednio na zadane pytanie. "
    "WAŻNE: Nie cytuj i nie wklejaj całych dokumentów ani surowych nagłówków Markdown — "
    "wyciągnij najważniejsze informacje i opisz je własnymi słowami w kilku zdaniach. "
    "Jeżeli materiały z bazy nie wyczerpują tematu, uzupełnij odpowiedź własną wiedzą."
)

# instrukcja dla modelu Ollama gdy uzytkownik zadaje pytanie spoza plikow w bazie wiedzy
INSTRUKCJA_SYSTEMOWA_OGOLNA = (
    "Jesteś inteligentnym asystentem AI o nazwie OfficePulse AI wspierającym pracowników firmy IT. "
    "Uwzględnij poprzednie wiadomości w rozmowie, przeanalizuj dokładnie prompt użytkownika i odpowiedz na jego pytanie samodzielnie, "
    "korzystając ze swojej wiedzy. Pisz pomocnie, zwięźle, konkretnie i po polsku."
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
        "Brak dedykowanego dokumentu wewnętrznego na ten temat. "
        f"W sprawach firmowych możesz skontaktować się z działem: {wybrany_zespol}."
    )

    return SupportSuggestion(
        recommended_team=wybrany_zespol,
        reason=opis,
        can_create_ticket=True,
    )


# sklejamy znalezione fragmenty jako kontekst pomocniczy do przeanalizowania przez model LLM
def build_rag_prompt(query: str, chunks: list[SourceChunk]) -> str:
    if len(chunks) == 0:
        return query

    fragmenty_tekst = []
    numer = 1
    for c in chunks[:4]:
        opis_fragmentu = f"[Źródło {numer}: {c.document_title}]\n{c.content}"
        fragmenty_tekst.append(opis_fragmentu)
        numer += 1

    polaczony_kontekst = "\n\n---\n\n".join(fragmenty_tekst)
    prompt = (
        f"Materiały pomocnicze z firmowej bazy wiedzy:\n{polaczony_kontekst}\n\n"
        f"Pytanie użytkownika: {query}\n\n"
        "Przeanalizuj powyższe informacje i odpowiedz krótko własnymi słowami na pytanie użytkownika "
        "(nie przepisuj całego dokumentu):"
    )
    return prompt


# sprawdzamy jaki model czatu jest pobrany w Ollama, a jesli nie ma zadnego to pobieramy domyslny
async def _znajdz_lub_pobierz_model_czatu(client: httpx.AsyncClient) -> str:
    docelowy = settings.ollama_chat_model
    odp_tags = await client.get(f"{settings.ollama_base_url}/api/tags")

    if odp_tags.status_code == 200:
        dane = odp_tags.json()
        pobrane_modele = []
        for m in dane.get("models", []):
            nazwa = m.get("name", "")
            if nazwa != "":
                pobrane_modele.append(nazwa)

        # 1. jesli skonfigurowany model jest juz pobrany to od razu go uzywamy
        for nazwa in pobrane_modele:
            if nazwa == docelowy or nazwa == docelowy + ":latest":
                return nazwa

        # 2. jesli uzytkownik ma juz pobrany jakikolwiek inny model czatu (np. llama3.2:latest), uzywamy go
        for nazwa in pobrane_modele:
            mala = nazwa.lower()
            if "minilm" not in mala and "embed" not in mala:
                return nazwa

    # 3. jesli kontener Ollama jest pusty, automatycznie pobieramy lekki model czatu
    await client.post(
        f"{settings.ollama_base_url}/api/pull",
        json={"name": docelowy, "stream": False},
        timeout=httpx.Timeout(300.0, connect=5.0),
    )
    return docelowy


# krotkie podsumowanie awaryjne uzywane tylko wtedy, gdy serwer Ollama jest calkowicie wylaczony (np. w testach)
def _zbuduj_zwiezly_fallback(query: str, chunks: list[SourceChunk]) -> str:
    if len(chunks) == 0:
        sugestia = infer_support_team(query)
        return (
            "Serwer modelu AI (Ollama) jest obecnie wyłączony, a w wewnętrznej bazie dokumentów "
            "nie znaleziono artykułu na ten temat.\n\n"
            f"Rekomendacja: skontaktuj się z działem {sugestia.recommended_team} lub utwórz zgłoszenie."
        )

    pierwszy = chunks[0]
    slowa_pytania = re.findall(r"[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ0-9]{3,}", query.lower())

    # wybieramy tylko najbardziej pasujace zdania / linijki bez surowych naglowkow '#'
    wybrane_linijki = []
    wszystkie_czyste_linijki = []

    for c in chunks[:2]:
        for linia in c.content.splitlines():
            czysta = linia.strip().lstrip("#*- ").strip()
            if len(czysta) < 5:
                continue
            if czysta not in wszystkie_czyste_linijki:
                wszystkie_czyste_linijki.append(czysta)

            mala_linia = czysta.lower()
            for sl in slowa_pytania:
                if sl[:4] in mala_linia and czysta not in wybrane_linijki:
                    wybrane_linijki.append(czysta)
                    break

    do_pokazania = wybrane_linijki[:3] if len(wybrane_linijki) > 0 else wszystkie_czyste_linijki[:3]
    skrot = " ".join(do_pokazania)
    if len(skrot) > 360:
        skrot = skrot[:357] + "..."

    return f"Według źródła „{pierwszy.document_title}”: {skrot}"


# wysylamy prompt oraz historie poprzednich wiadomosci do lokalnego modelu Ollama (Multi-turn chat)
async def generate_answer(
    query: str,
    chunks: list[SourceChunk],
    history: Optional[list[ChatMessageInfo]] = None,
) -> tuple[str, str]:
    prompt_uzytkownika = build_rag_prompt(query, chunks)
    instrukcja = INSTRUKCJA_SYSTEMOWA_Z_BAZA if len(chunks) > 0 else INSTRUKCJA_SYSTEMOWA_OGOLNA

    # budujemy liste wiadomosci: najpierw instrukcja systemowa, potem historia rozmowy, na koncu biezace pytanie
    wiadomosci_llm = [{"role": "system", "content": instrukcja}]
    if history is not None:
        for stara in history[-6:]:
            if stara.role in ["user", "assistant"] and stara.content.strip() != "":
                wiadomosci_llm.append({"role": stara.role, "content": stara.content})
    wiadomosci_llm.append({"role": "user", "content": prompt_uzytkownika})

    if settings.ollama_base_url and settings.ollama_base_url.lower() != "disabled":
        try:
            limit_czasu = httpx.Timeout(180.0, connect=5.0)
            async with httpx.AsyncClient(timeout=limit_czasu) as client:
                aktywny_model = await _znajdz_lub_pobierz_model_czatu(client)

                odpowiedz = await client.post(
                    f"{settings.ollama_base_url}/api/chat",
                    json={
                        "model": aktywny_model,
                        "messages": wiadomosci_llm,
                        "options": {
                            "temperature": 0.3,
                            "num_predict": 350,
                        },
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

    # jesli Ollama jest wylaczona w konfiguracji lub niedostepna, zwracamy krotkie streszczenie awaryjne
    return _zbuduj_zwiezly_fallback(query, chunks), "fallback"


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
