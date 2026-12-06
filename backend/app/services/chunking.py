import io
from pypdf import PdfReader


# wyciagamy zwykly tekst z przeslanego pliku (PDF albo zwykly plik tekstowy/markdown)
def extract_text_from_file(content_bytes: bytes, filename: str) -> str:
    nazwa_mala = filename.lower()

    if nazwa_mala.endswith(".pdf"):
        czytnik = PdfReader(io.BytesIO(content_bytes))
        tekst_stron = []
        for strona in czytnik.pages:
            tekst = strona.extract_text()
            if tekst:
                tekst_stron.append(tekst)
        polaczony_pdf = "\n\n".join(tekst_stron)
        # usuwamy ewentualne znaki zerowe (NUL), ktorych nie przyjmuje PostgreSQL
        return polaczony_pdf.replace("\x00", "").strip()

    # sprawdzamy kodowanie pliku tekstowego (obsuga UTF-16 z Windows PowerShell, UTF-8 BOM oraz CP1250)
    if content_bytes.startswith(b"\xff\xfe") or content_bytes.startswith(b"\xfe\xff"):
        zdekodowany = content_bytes.decode("utf-16", errors="replace")
    elif content_bytes.startswith(b"\xef\xbb\xbf"):
        zdekodowany = content_bytes.decode("utf-8-sig", errors="replace")
    else:
        try:
            zdekodowany = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            zdekodowany = content_bytes.decode("cp1250", errors="replace")

    # usuwamy znaki zerowe i biale znaki na koncach
    zdekodowany = zdekodowany.replace("\x00", "")
    return zdekodowany.strip()


# dzielimy dlugi tekst dokumentu na mniejsze kawalki (chunki) z niewielka zakladka
def chunk_text(text: str, chunk_size: int = 550, overlap: int = 80) -> list[str]:
    oczyszczony = text.replace("\r\n", "\n").strip()
    if not oczyszczony:
        return []

    # najpierw dzielimy tekst po pustych liniach na akapity
    surowe_akapity = oczyszczony.split("\n\n")
    akapity = []
    for akapit in surowe_akapity:
        if akapit.strip():
            akapity.append(akapit.strip())

    fragmenty = []
    aktualny_fragment = ""

    for akapit in akapity:
        # jesli kolejny akapit zmiesci sie w limicie znakow to doklejamy go do obecnego
        if len(aktualny_fragment) + len(akapit) + 2 <= chunk_size:
            if aktualny_fragment == "":
                aktualny_fragment = akapit
            else:
                aktualny_fragment = aktualny_fragment + "\n\n" + akapit
        else:
            # zapisujemy dotychczasowy fragment i zostawiamy koncowke jako overlap
            koncowka = ""
            if aktualny_fragment != "":
                fragmenty.append(aktualny_fragment)
                if overlap > 0 and len(aktualny_fragment) > overlap:
                    koncowka = aktualny_fragment[-overlap:]

            # jesli pojedynczy akapit jest bardzo dlugi to tniemy go po slowach
            if len(akapit) <= chunk_size:
                if koncowka != "":
                    aktualny_fragment = koncowka + "\n" + akapit
                else:
                    aktualny_fragment = akapit
            else:
                slowa = akapit.split()
                bufor = koncowka
                for slowo in slowa:
                    if len(bufor) + len(slowo) + 1 <= chunk_size:
                        bufor = (bufor + " " + slowo).strip()
                    else:
                        if bufor != "":
                            fragmenty.append(bufor)
                        if overlap > 0 and len(bufor) > overlap:
                            bufor = (bufor[-overlap:] + " " + slowo).strip()
                        else:
                            bufor = slowo
                aktualny_fragment = bufor

    if aktualny_fragment != "":
        fragmenty.append(aktualny_fragment)

    return fragmenty
