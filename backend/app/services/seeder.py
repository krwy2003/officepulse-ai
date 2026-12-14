from pathlib import Path

from app.config import settings
from app.dependencies import store
from app.services.chunking import chunk_text, extract_text_from_file
from app.services.embeddings import get_embedding


# przy starcie serwera tworzymy tabele i wgrywamy przykladowe dokumenty jesli baza jest pusta
async def seed_initial_documents() -> None:
    try:
        store.ensure_schema_and_seed()
        istniejace = store.list_documents()
        if len(istniejace) > 0:
            return
    except Exception:
        return

    katalog_seed = Path(settings.seed_docs_dir)
    if not katalog_seed.exists():
        lokalny_katalog = Path(__file__).resolve().parents[2] / "seed_docs"
        if lokalny_katalog.exists():
            katalog_seed = lokalny_katalog

    if not katalog_seed.exists():
        return

    # przechodzimy po plikach markdown w folderze seed_docs i zapisujemy je w bazie
    pliki = sorted(katalog_seed.glob("*.md"))
    for sciezka in pliki:
        surowe_bajty = sciezka.read_bytes()
        tekst = extract_text_from_file(surowe_bajty, sciezka.name)
        fragmenty = chunk_text(tekst, settings.chunk_size, settings.chunk_overlap)
        if len(fragmenty) == 0:
            continue

        linie = tekst.splitlines()
        if len(linie) > 0:
            tytul = linie[0].lstrip("# ").strip()
        else:
            tytul = sciezka.stem

        if tytul == "":
            tytul = sciezka.stem

        # dobieramy domyslna kategorie na podstawie nazwy pliku startowego
        nazwa_mala = sciezka.name.lower()
        kategoria = "Ogólne"
        if "kubernetes" in nazwa_mala or "microservice" in nazwa_mala or "backup" in nazwa_mala:
            kategoria = "DevOps"
        elif "onboarding" in nazwa_mala:
            kategoria = "Onboarding"
        elif "hr" in nazwa_mala:
            kategoria = "HR"

        # przy indeksowaniu dolaczamy tytul, kategorie i nazwe pliku do tekstu wektora
        pary_fragment_wektor = []
        for frag in fragmenty:
            tekst_do_wektora = (
                f"Tytuł dokumentu: {tytul}\n"
                f"Kategoria: {kategoria}\n"
                f"Nazwa pliku: {sciezka.name}\n\n{frag}"
            )
            wektor = await get_embedding(tekst_do_wektora)
            pary_fragment_wektor.append((frag, wektor))

        store.create_document(
            title=tytul,
            filename=sciezka.name,
            author="OfficePulse Seed",
            source_path=f"seed_docs/{sciezka.name}",
            content_type="text/markdown",
            raw_content=tekst,
            chunks_with_embeddings=pary_fragment_wektor,
            category=kategoria,
        )
