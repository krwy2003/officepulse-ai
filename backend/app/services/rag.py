import random
import re
import time

from app.config import settings
from app.dependencies import store
from app.schemas.chat import ChatResponse
from app.services.embeddings import get_embedding
from app.services.llm import generate_answer, infer_support_team


# glowny proces wyszukiwania informacji (RAG) dla zapytania z czatu
async def process_chat(query: str, session_id: str) -> ChatResponse:
    czas_start = time.time()

    # krok 1: zamieniamy pytanie uzytkownika na wektor liczbowy
    wektor_pytania = await get_embedding(query)

    # krok 2: szukamy najbardziej podobnych fragmentow w bazie danych
    znalezione = store.search_chunks(wektor_pytania, top_k=settings.top_k_chunks)

    pasujace_fragmenty = []
    for fragment in znalezione:
        if fragment.similarity >= settings.similarity_threshold:
            pasujace_fragmenty.append(fragment)

    # zapisujemy pytanie uzytkownika w historii rozmowy
    store.add_message(session_id, "user", query, [])

    # jesli zaden fragment nie przekroczyl progu podobienstwa to proponujemy kontakt ze wsparciem
    if len(pasujace_fragmenty) == 0:
        sugestia = infer_support_team(query)
        odpowiedz_brak = (
            "Nie znalazłem w bazie wiedzy dokumentacji odpowiadającej na Twoje pytanie.\n\n"
            f"Rekomendacja: skontaktuj się z działem {sugestia.recommended_team} "
            "lub utwórz zgłoszenie przyciskiem poniżej."
        )
        store.add_message(session_id, "assistant", odpowiedz_brak, [])

        czas_ms = int((time.time() - czas_start) * 1000)
        najlepsze_podobienstwo = None
        if len(znalezione) > 0:
            najlepsze_podobienstwo = znalezione[0].similarity

        store.log_query(session_id, query, 0, najlepsze_podobienstwo, True, czas_ms)

        return ChatResponse(
            session_id=session_id,
            answer=odpowiedz_brak,
            sources=[],
            missing_knowledge=True,
            support_suggestion=sugestia,
            llm_mode="none",
        )

    # krok 3 i 4: budujemy prompt i generujemy odpowiedz przez model Ollama
    odpowiedz_ai, tryb_llm = await generate_answer(query, pasujace_fragmenty)

    lista_zrodel = []
    for zrodlo in pasujace_fragmenty:
        lista_zrodel.append(zrodlo.model_dump())

    store.add_message(session_id, "assistant", odpowiedz_ai, lista_zrodel)

    czas_ms = int((time.time() - czas_start) * 1000)
    czy_fallback = tryb_llm != "ollama"
    store.log_query(
        session_id,
        query,
        len(pasujace_fragmenty),
        pasujace_fragmenty[0].similarity,
        czy_fallback,
        czas_ms,
    )

    return ChatResponse(
        session_id=session_id,
        answer=odpowiedz_ai,
        sources=pasujace_fragmenty,
        missing_knowledge=False,
        support_suggestion=None,
        llm_mode=tryb_llm,
    )


# losujemy proponowane pytania do czatu na podstawie dokumentow w bazie i listy zgloszen
def build_random_suggestions(limit: int = 4) -> list[str]:
    pytania_z_dokumentow = []
    pytania_ze_zgloszen = []

    # budujemy pytania na podstawie tytulow i naglowkow dokumentow
    dokumenty = store.list_documents()
    for dok in dokumenty:
        tytul = dok.title.strip()
        if tytul == "":
            continue

        maly_tytul = tytul.lower()
        if tytul.endswith("?"):
            pytania_z_dokumentow.append(tytul)
        elif maly_tytul.startswith("konfiguracja "):
            pytania_z_dokumentow.append("Jak przebiega " + tytul[0].lower() + tytul[1:] + "?")
        elif maly_tytul.startswith("procedura ") or maly_tytul.startswith("instrukcja "):
            pytania_z_dokumentow.append("Jak wygląda " + tytul[0].lower() + tytul[1:] + "?")
        elif maly_tytul.startswith("struktura "):
            pytania_z_dokumentow.append("Jaka jest " + tytul[0].lower() + tytul[1:] + "?")
        else:
            pytania_z_dokumentow.append(f"Jakie informacje zawiera dokument „{tytul}”?")

        szczegoly = store.get_document(dok.id)
        if szczegoly is not None and szczegoly.raw_content != "":
            for linia in szczegoly.raw_content.splitlines():
                czysta_linia = linia.strip()
                if czysta_linia.startswith("## "):
                    naglowek = czysta_linia[3:].strip()
                    if naglowek != "":
                        pytania_z_dokumentow.append(f"Opisz „{naglowek}” ({tytul})")

    # budujemy pytania na podstawie aktualnych zgloszen (ticketow)
    zgloszenia = store.list_tickets()
    for t in zgloszenia:
        surowy_tytul = t.title.strip()
        if surowy_tytul == "":
            continue

        oczyszczony = re.sub(r"^brak w bazie wiedzy:\s*", "", surowy_tytul, flags=re.IGNORECASE).strip()
        if oczyszczony == "":
            continue

        if oczyszczony.endswith("?"):
            pytania_ze_zgloszen.append(oczyszczony)
        elif oczyszczony.lower().startswith("brak dostępu do "):
            reszta = oczyszczony[16:].strip()
            pytania_ze_zgloszen.append(f"Jak uzyskać dostęp do {reszta}?")
        else:
            pytania_ze_zgloszen.append(f"Czy w bazie wiedzy opisano temat zgłoszenia: „{oczyszczony}”?")

    # usuwamy ewentualne powtorzenia w prosty sposob
    unikalne_dok = []
    for p in pytania_z_dokumentow:
        if p not in unikalne_dok:
            unikalne_dok.append(p)

    unikalne_zgloszenia = []
    for p in pytania_ze_zgloszen:
        if p not in unikalne_zgloszenia and p not in unikalne_dok:
            unikalne_zgloszenia.append(p)

    random.shuffle(unikalne_dok)
    random.shuffle(unikalne_zgloszenia)

    # bierzemy po polowie z dokumentow i ze zgloszen zeby lista byla zroznicowana
    polowa = max(1, limit // 2)
    wybrane = []

    for p in unikalne_dok[:polowa]:
        wybrane.append(p)

    brakuje = limit - len(wybrane)
    for p in unikalne_zgloszenia[:brakuje]:
        wybrane.append(p)

    # jesli nadal jest mniej niz limit to dobieramy z pozostalych
    if len(wybrane) < limit:
        pozostale = unikalne_dok[polowa:] + unikalne_zgloszenia[brakuje:]
        random.shuffle(pozostale)
        for p in pozostale:
            if len(wybrane) >= limit:
                break
            wybrane.append(p)

    random.shuffle(wybrane)
    return wybrane
