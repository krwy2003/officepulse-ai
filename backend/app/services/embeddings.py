import hashlib
import math
import re
import httpx

from app.config import settings


# prosta zamiana polskich znakow na zwykle litery do zapasowego generowania wektorow
POLSKIE_ZNAKI = str.maketrans("ąćęłńóśźż", "acelnoszz")


def _uprosc_tekst(text: str) -> str:
    maly = text.lower()
    return maly.translate(POLSKIE_ZNAKI)


# dopasowujemy dlugosc wektora zeby zawsze mial dokladnie 384 liczby (tyle ile w bazie pgvector)
def _dopasuj_wymiar(wektor: list[float], docelowy_wymiar: int) -> list[float]:
    if len(wektor) == docelowy_wymiar:
        return wektor

    if len(wektor) > docelowy_wymiar:
        nowy_wektor = wektor[:docelowy_wymiar]
    else:
        brakuje = docelowy_wymiar - len(wektor)
        nowy_wektor = wektor + ([0.0] * brakuje)

    # normalizujemy dlugosc wektora
    suma_kwadratow = 0.0
    for wartosc in nowy_wektor:
        suma_kwadratow += wartosc * wartosc

    dlugosc = math.sqrt(suma_kwadratow)
    if dlugosc == 0:
        return nowy_wektor

    znormalizowany = []
    for wartosc in nowy_wektor:
        znormalizowany.append(wartosc / dlugosc)
    return znormalizowany


# awaryjne tworzenie wektora na bazie slow gdy lokalny serwer Ollama jest wylaczony
def fallback_embedding(text: str, dim: int = settings.embedding_dim) -> list[float]:
    wektor = [0.0] * dim
    prosty_tekst = _uprosc_tekst(text)
    slowa = re.findall(r"[a-z0-9_]+", prosty_tekst)

    if len(slowa) == 0:
        wektor[0] = 1.0
        return wektor

    # dla kazdego slowa i jego poczatku (rdzenia) wyliczamy indeks w tablicy 384 liczb
    for slowo in slowa:
        elementy = [slowo]
        if len(slowo) >= 4:
            elementy.append(slowo[:4])

        for el in elementy:
            skrot = hashlib.md5(el.encode("utf-8")).hexdigest()
            liczba = int(skrot[:8], 16)
            indeks = liczba % dim
            wektor[indeks] += 1.0

    # dzielimy przez dlugosc wektora zeby podobienstwo cosinusowe dzialalo poprawnie
    suma_kwadratow = 0.0
    for wartosc in wektor:
        suma_kwadratow += wartosc * wartosc

    dlugosc = math.sqrt(suma_kwadratow)
    if dlugosc == 0:
        return wektor

    wynik = []
    for wartosc in wektor:
        wynik.append(wartosc / dlugosc)
    return wynik


# glowna funkcja pobierajaca osadzenie wektorowe z serwera Ollama
async def get_embedding(text: str) -> list[float]:
    if not settings.ollama_base_url or settings.ollama_base_url.lower() == "disabled":
        return fallback_embedding(text, settings.embedding_dim)

    try:
        limit_czasu = httpx.Timeout(20.0, connect=2.0)
        async with httpx.AsyncClient(timeout=limit_czasu) as client:
            odpowiedz = await client.post(
                f"{settings.ollama_base_url}/api/embed",
                json={"model": settings.ollama_embed_model, "input": text},
            )
            # jesli model wektorowy nie byl jeszcze pobrany w Ollama, pobieramy go automatycznie
            if odpowiedz.status_code == 404:
                await client.post(
                    f"{settings.ollama_base_url}/api/pull",
                    json={"name": settings.ollama_embed_model, "stream": False},
                    timeout=httpx.Timeout(120.0, connect=3.0),
                )
                odpowiedz = await client.post(
                    f"{settings.ollama_base_url}/api/embed",
                    json={"model": settings.ollama_embed_model, "input": text},
                )

            if odpowiedz.status_code == 200:
                dane = odpowiedz.json()
                lista_wektorow = dane.get("embeddings")
                if lista_wektorow and len(lista_wektorow) > 0:
                    return _dopasuj_wymiar(lista_wektorow[0], settings.embedding_dim)
    except Exception:
        # jesli nie udalo sie polaczyc z Ollama to uzywamy prostego wektora zapasowego
        pass

    return fallback_embedding(text, settings.embedding_dim)
