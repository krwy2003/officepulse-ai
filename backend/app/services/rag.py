import os
import random
import re
import time
from typing import Optional

from app.config import settings
from app.dependencies import store
from app.schemas.chat import ChatResponse, SourceChunk
from app.services.embeddings import get_embedding
from app.services.llm import generate_answer, infer_support_team

# lista prostych slow pomocniczych, ktore pomijamy przy wyszukiwaniu slow kluczowych w pytaniu
STOP_SLOWA = [
    "jak", "jaka", "jaki", "jakie", "jakim", "czy", "jest", "sa", "są", "sie", "się",
    "oraz", "albo", "lub", "dla", "przy", "nad", "pod", "bez", "przez", "po", "do",
    "na", "we", "ze", "od", "za", "co", "kto", "gdzie", "kiedy", "dlaczego", "ile",
    "informacje", "informacji", "zawiera", "znajduje", "znajduja", "znajdują",
    "dokument", "dokumencie", "dokumentu", "dokumentacji", "plik", "pliku",
    "baza", "bazie", "wiedzy", "temat", "opisz", "opisano", "powiedz", "pokaz", "pokaż",
    "wypisz", "podaj", "mozna", "można", "mamy", "systemie", "firmie",
    "the", "and", "for", "with", "what", "how",
]


# funkcja zamienia tekst na male litery i usuwa znaki interpunkcyjne oraz cudzyslowy (np. „Hello World”)
def _oczysc_tekst(tekst: str) -> str:
    maly = tekst.lower()
    bez_znakow = re.sub(r"[^a-z0-9ąćęłńóśźż._-]+", " ", maly)
    czysty = " ".join(bez_znakow.split())
    return czysty


# wyciagamy z pytania najwazniejsze slowa kluczowe (bez krotkich spojnikow i slow ogolnych)
def _wyciagnij_slowa_kluczowe(pytanie: str) -> list[str]:
    czyste = _oczysc_tekst(pytanie)
    wszystkie_slowa = czyste.split(" ")
    wynik = []
    for slowo in wszystkie_slowa:
        oczyszczone_slowo = slowo.strip("._-")
        if len(oczyszczone_slowo) >= 2 and oczyszczone_slowo not in STOP_SLOWA:
            if oczyszczone_slowo not in wynik:
                wynik.append(oczyszczone_slowo)
    return wynik


# sprawdzamy czy podane slowo kluczowe (lub jego poczatek przy odmianie przez przypadki) wystepuje w tekscie
def _czy_slowo_pasuje(slowo: str, tekst_maly: str) -> bool:
    if slowo in tekst_maly:
        return True
    # dla dluzszych polskich wyrazow sprawdzamy tez rdzen (pierwsze 5 liter, np. "urlop" dla "urlopowych")
    if len(slowo) >= 5:
        rdzen = slowo[:5]
        if rdzen in tekst_maly:
            return True
    return False


# przeszukujemy aktualne dokumenty w bazie po tytule, nazwie pliku oraz slowach kluczowych (opcjonalnie w jednej kategorii)
def _szukaj_w_dokumentach_tekstowo(query: str, category: Optional[str] = None) -> list[SourceChunk]:
    dopasowane = []
    czyste_pytanie = _oczysc_tekst(query)
    slowa_pytania = _wyciagnij_slowa_kluczowe(query)

    # pobieramy zawsze aktualna liste dokumentow prosto z bazy (z uwzglednieniem filtra kategorii)
    dokumenty = store.list_documents(category=category)

    for dok in dokumenty:
        szczegoly = store.get_document(dok.id)
        if szczegoly is None or len(szczegoly.chunks) == 0:
            continue

        czysty_tytul = _oczysc_tekst(dok.title)
        czysta_nazwa_pliku = _oczysc_tekst(dok.filename)
        nazwa_bez_rozszerzenia = _oczysc_tekst(os.path.splitext(dok.filename)[0])

        # 1. sprawdzamy czy uzytkownik podal w pytaniu wprost tytul dokumentu lub nazwe pliku
        trafiono_tytul = False
        if czysty_tytul != "" and len(czysty_tytul) >= 2 and czysty_tytul in czyste_pytanie:
            trafiono_tytul = True
        elif czysta_nazwa_pliku != "" and czysta_nazwa_pliku in czyste_pytanie:
            trafiono_tytul = True
        elif nazwa_bez_rozszerzenia != "" and len(nazwa_bez_rozszerzenia) >= 3 and nazwa_bez_rozszerzenia in czyste_pytanie:
            trafiono_tytul = True

        if trafiono_tytul:
            # jesli padla nazwa dokumentu, bierzemy jego poczatkowe fragmenty zeby czat znal caly kontekst
            for ch in szczegoly.chunks[:3]:
                dopasowane.append(
                    SourceChunk(
                        chunk_id=ch.id,
                        document_id=dok.id,
                        document_title=dok.title,
                        source_path=dok.source_path,
                        author=dok.author,
                        category=dok.category,
                        similarity=0.95,
                        content=ch.content,
                    )
                )
            continue

        # 2. jesli nie padl pelny tytul, sprawdzamy ile slow kluczowych pasuje do tytulu i fragmentow
        if len(slowa_pytania) == 0:
            continue

        minimalna_liczba_trafien = 1
        if len(slowa_pytania) >= 2:
            minimalna_liczba_trafien = 2

        for ch in szczegoly.chunks:
            tekst_razem = (dok.title + " " + dok.filename + " " + ch.content).lower()
            ile_trafien = 0
            for slowo in slowa_pytania:
                if _czy_slowo_pasuje(slowo, tekst_razem):
                    ile_trafien += 1

            if ile_trafien >= minimalna_liczba_trafien:
                # przeliczamy odsetek trafionych slow na ocene podobienstwa
                udzial = ile_trafien / len(slowa_pytania)
                ocena = round(0.35 + (0.50 * udzial), 4)
                dopasowane.append(
                    SourceChunk(
                        chunk_id=ch.id,
                        document_id=dok.id,
                        document_title=dok.title,
                        source_path=dok.source_path,
                        author=dok.author,
                        category=dok.category,
                        similarity=ocena,
                        content=ch.content,
                    )
                )

    # sortujemy znalezione fragmenty od najwyzszego dopasowania
    dopasowane.sort(key=lambda el: el.similarity, reverse=True)
    return dopasowane


# sprawdzamy czy uzytkownik pyta o aktualny stan innych sekcji systemu (spis dokumentow, zgloszenia, uzytkownicy)
def _szukaj_w_danych_systemowych(query: str) -> list[SourceChunk]:
    wyniki_systemowe = []
    male_pytanie = query.lower()

    # A. pytanie o ogolna liste / liczbe dokumentow w bazie wiedzy
    frazy_lista_dok = [
        "jakie dokumenty",
        "jakie są dokumenty",
        "jakie sa dokumenty",
        "lista dokument",
        "wszystkie dokumenty",
        "ile dokument",
        "ile jest dokument",
        "jakie pliki",
        "spis dokument",
    ]
    pyta_o_liste_dok = False
    for fraza in frazy_lista_dok:
        if fraza in male_pytanie:
            pyta_o_liste_dok = True
            break

    if pyta_o_liste_dok:
        aktualne_dok = store.list_documents()
        if len(aktualne_dok) > 0:
            wiersze_dok = [f"Aktualna liczba dokumentów w Bazie Wiedzy: {len(aktualne_dok)}."]
            for d in aktualne_dok:
                wiersze_dok.append(
                    f"- Tytuł: „{d.title}” | Plik: {d.filename} | Autor: {d.author} | Fragmenty: {d.chunk_count}"
                )
            wyniki_systemowe.append(
                SourceChunk(
                    chunk_id="sys-documents-list",
                    document_id="system-documents",
                    document_title="Aktualny spis dokumentów w Bazie Wiedzy",
                    source_path="system/documents",
                    author="System",
                    similarity=0.96,
                    content="\n".join(wiersze_dok),
                )
            )

    # B. pytanie o zgloszenia wsparcia (pomijamy sugestie sprawdzajaca brak dokumentacji w bazie wiedzy)
    czy_pytanie_o_brak_w_bazie = male_pytanie.startswith("czy w bazie wiedzy opisano temat zgłoszenia")
    if not czy_pytanie_o_brak_w_bazie:
        slowa_o_zgloszeniach = ["zgłoszen", "zgloszen", "ticket", "incydent"]
        pyta_o_zgloszenia = False
        for sl in slowa_o_zgloszeniach:
            if sl in male_pytanie:
                pyta_o_zgloszenia = True
                break

        if pyta_o_zgloszenia:
            zgloszenia = store.list_tickets()
            if len(zgloszenia) > 0:
                wiersze_t = [f"Aktualna liczba zgłoszeń wsparcia w systemie: {len(zgloszenia)}."]
                for t in zgloszenia[:10]:
                    wiersze_t.append(
                        f"- Tytuł: „{t.title}” | Status: {t.status} | Priorytet: {t.priority} "
                        f"| Zespół: {t.target_team} | Autor: {t.created_by}\n  Opis: {t.description}"
                    )
                wyniki_systemowe.append(
                    SourceChunk(
                        chunk_id="sys-tickets-list",
                        document_id="system-tickets",
                        document_title="Aktualne zgłoszenia wsparcia (Tickets)",
                        source_path="system/tickets",
                        author="System",
                        similarity=0.94,
                        content="\n".join(wiersze_t),
                    )
                )

    # C. pytanie o konta uzytkownikow, pracownikow lub administratorow w systemie
    slowa_o_uzytkownikach = [
        "użytkowni",
        "uzytkowni",
        "pracowni",
        "administrator",
        "kto pracuje",
        "lista kont",
        "kto jest w dziale",
    ]
    pyta_o_ludzi = False
    for sl in slowa_o_uzytkownikach:
        if sl in male_pytanie:
            pyta_o_ludzi = True
            break

    if pyta_o_ludzi:
        uzytkownicy = store.list_users()
        if len(uzytkownicy) > 0:
            wiersze_u = [f"Zarejestrowani użytkownicy w systemie ({len(uzytkownicy)}):"]
            for u in uzytkownicy:
                email_info = u.email if u.email != "" else "brak"
                wiersze_u.append(
                    f"- {u.full_name} (login: {u.username}, rola: {u.role}, dział: {u.department}, e-mail: {email_info})"
                )
            wyniki_systemowe.append(
                SourceChunk(
                    chunk_id="sys-users-list",
                    document_id="system-users",
                    document_title="Lista użytkowników i działów w systemie",
                    source_path="system/users",
                    author="System",
                    similarity=0.92,
                    content="\n".join(wiersze_u),
                )
            )

    return wyniki_systemowe


# glowny proces wyszukiwania informacji (RAG) z pamiecia historii rozmowy i filtrem kategorii
async def process_chat(
    query: str,
    session_id: str,
    category: Optional[str] = None,
) -> ChatResponse:
    czas_start = time.time()

    # pobieramy poprzednie wiadomosci z tej sesji zanim dopiszemy nowe pytanie (Multi-turn context)
    historia_sesji = store.get_session_messages(session_id)
    ostatnie_wiadomosci = historia_sesji[-6:]

    # krok 1: zamieniamy pytanie uzytkownika na wektor liczbowy i szukamy w bazie wektorowej
    wektor_pytania = await get_embedding(query)
    znalezione_wektorowo = store.search_chunks(
        wektor_pytania, top_k=settings.top_k_chunks, category=category
    )

    # krok 2: dodatkowo przeszukujemy aktualna baze po tytulach dokumentow, slowach kluczowych i danych systemu
    znalezione_tekstowo = _szukaj_w_dokumentach_tekstowo(query, category=category)
    znalezione_systemowe = []
    if category is None or category == "" or category.lower() == "all":
        znalezione_systemowe = _szukaj_w_danych_systemowych(query)

    # laczymy wszystkie dopasowane zrodla bez powtorzen (najpierw najdokladniejsze trafienia)
    pasujace_fragmenty = []
    dodane_id = []

    for frag in znalezione_systemowe:
        if frag.chunk_id not in dodane_id:
            pasujace_fragmenty.append(frag)
            dodane_id.append(frag.chunk_id)

    for frag in znalezione_tekstowo:
        if frag.chunk_id not in dodane_id:
            pasujace_fragmenty.append(frag)
            dodane_id.append(frag.chunk_id)

    for frag in znalezione_wektorowo:
        if frag.similarity >= settings.similarity_threshold:
            if frag.chunk_id not in dodane_id:
                pasujace_fragmenty.append(frag)
                dodane_id.append(frag.chunk_id)

    # jesli uzytkownik zadal krotkie pytanie doprecyzowujace (np. "a na Ubuntu?") i samo nie znalazlo dokumentow,
    # probujemy wyszukac z dopisaniem poprzedniego pytania z historii rozmowy
    if len(pasujace_fragmenty) == 0 and len(ostatnie_wiadomosci) > 0:
        poprzednie_pytanie_usera = ""
        for m in reversed(ostatnie_wiadomosci):
            if m.role == "user":
                poprzednie_pytanie_usera = m.content
                break

        if poprzednie_pytanie_usera != "" and len(query.split()) <= 7:
            polaczone_zapytanie = poprzednie_pytanie_usera + " " + query
            wektor_polaczony = await get_embedding(polaczone_zapytanie)
            dodatkowe_wekt = store.search_chunks(
                wektor_polaczony, top_k=settings.top_k_chunks, category=category
            )
            dodatkowe_tekst = _szukaj_w_dokumentach_tekstowo(polaczone_zapytanie, category=category)

            for frag in dodatkowe_tekst:
                if frag.chunk_id not in dodane_id:
                    pasujace_fragmenty.append(frag)
                    dodane_id.append(frag.chunk_id)
            for frag in dodatkowe_wekt:
                if frag.similarity >= settings.similarity_threshold and frag.chunk_id not in dodane_id:
                    pasujace_fragmenty.append(frag)
                    dodane_id.append(frag.chunk_id)

    # sortujemy koncowa liste po podobienstwie i zostawiamy maksymalnie 6 najlepszych fragmentow
    pasujace_fragmenty.sort(key=lambda el: el.similarity, reverse=True)
    pasujace_fragmenty = pasujace_fragmenty[:6]

    # zapisujemy pytanie uzytkownika w historii rozmowy
    store.add_message(session_id, "user", query, [])

    # jesli w bazie wiedzy nie ma dokumentow na ten temat, nadal prosimy model Ollama o przeanalizowanie pytania
    if len(pasujace_fragmenty) == 0:
        odpowiedz_ai, tryb_llm = await generate_answer(query, [], history=ostatnie_wiadomosci)
        sugestia = infer_support_team(query)

        store.add_message(session_id, "assistant", odpowiedz_ai, [])

        czas_ms = int((time.time() - czas_start) * 1000)
        najlepsze_podobienstwo = None
        if len(znalezione_wektorowo) > 0:
            najlepsze_podobienstwo = znalezione_wektorowo[0].similarity

        czy_fallback = tryb_llm != "ollama"
        store.log_query(session_id, query, 0, najlepsze_podobienstwo, czy_fallback, czas_ms)

        return ChatResponse(
            session_id=session_id,
            answer=odpowiedz_ai,
            sources=[],
            missing_knowledge=True,
            support_suggestion=sugestia,
            llm_mode=tryb_llm,
        )

    # krok 3 i 4: gdy znaleziono kontekst w bazie, model Ollama analizuje go razem z historia rozmowy
    odpowiedz_ai, tryb_llm = await generate_answer(query, pasujace_fragmenty, history=ostatnie_wiadomosci)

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


# losujemy proponowane pytania do czatu na podstawie dokumentow w bazie i listy zgloszen (z opcjonalnym filtrem kategorii)
def build_random_suggestions(limit: int = 4, category: Optional[str] = None) -> list[str]:
    pytania_z_dokumentow = []
    pytania_ze_zgloszen = []

    # budujemy pytania na podstawie tytulow i naglowkow dokumentow
    dokumenty = store.list_documents(category=category)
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
