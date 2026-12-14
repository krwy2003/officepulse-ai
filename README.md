# OfficePulse AI — Lokalny Asystent Wiedzy (RAG) i Komunikator Zespołu

Lokalny asystent AI (RAG) oraz platforma komunikacji wewnętrznej pomagająca firmom Tech/IT i nowoczesnym biurom w zarządzaniu wiedzą, onboardingiem nowych pracowników, współpracy między działami oraz ograniczaniu powtarzalnych zgłoszeń do działów HR i IT.

Szczegółowy opis struktury katalogów, podziału kodu na moduły oraz diagramy UML/ERD znajdują się w pliku [ARCHITECTURE.md](ARCHITECTURE.md).

![Schemat funkcjonalności i uprawnień OfficePulse AI](docs/features-diagram.svg)

---

## Główne funkcjonalności programu

1. **Czat AI z pamięcią rozmowy (Multi-turn RAG) i filtrowaniem działów**
   - Odpowiedzi generowane na podstawie firmowej bazy wiedzy (hybrydowe wyszukiwanie wektorowe `pgvector` HNSW + słowa kluczowe) z cytowaniem źródeł.
   - **Pamięć kontekstu rozmowy**: model LLM otrzymuje historię ostatnich wiadomości z bieżącej sesji, obsługuje krótkie dopytania doprecyzowujące oraz udostępnia przycisk **Nowa rozmowa**.
   - Filtrowanie zapytań i losowych propozycji pytań po wybranej kategorii / dziale.
   - Automatyczne wykrywanie luk w dokumentacji z propozycją utworzenia zgłoszenia do odpowiedniego zespołu.
2. **Komunikator pracowników (Czat zespołu) z powiadomieniami i statusem `Sent` / `Seen`**
   - Kanały działowe (`#ogólny`, `#IT / Helpdesk`, `#DevOps`, `#HR`, `#Onboarding`) oraz prywatne rozmowy 1-na-1 między pracownikami.
   - **Powiadomienia o nieprzeczytanych wiadomościach**: pasek powiadomienia u góry ekranu z szybkim przejściem do rozmowy, liczniki nieprzeczytanych wiadomości w menu bocznym, przy kanałach i osobach oraz w tytule karty przeglądarki `(N) OfficePulse AI`.
   - **Status odczytania na wzór X/Twitter**: każda wysłana wiadomość wyświetla status **`Sent`** (wysłano), który po odczytaniu przez odbiorcę zmienia się na **`Seen · HH:MM`** (lub **`Seen (odbiorca / liczba)`** na kanałach).
3. **Baza wiedzy z podziałem na kategorie / działy**
   - Pełny CRUD dokumentów: wgrywanie plików `.pdf`, `.md`, `.txt` oraz tworzenie i edycja dokumentów tekstowych w przeglądarce.
   - Przypisywanie i filtrowanie kategorii (`Ogólne`, `IT / Helpdesk`, `DevOps`, `HR`, `Onboarding`, `Bezpieczeństwo`).
4. **System zgłoszeń wsparcia (Tickets CRUD) + Wątki komentarzy**
   - Tworzenie, filtrowanie i obsługa zgłoszeń do zespołów IT, DevOps, HR i Security.
   - **Wątek komentarzy pod zgłoszeniem (`Komentarze (N)`)**: dyskusja między autorem zgłoszenia a działem wsparcia w oknie szczegółów zgłoszenia.
5. **Kontrola dostępu RBAC, walidacja RegEx i audyt jakości RAG**
   - Trzy role użytkowników (`employee`, `hr`, `admin`), walidacja formularzy logowania i rejestracji (RegEx) oraz blokada duplikatów loginów i adresów e-mail.
   - Panel zarządzania użytkownikami (tylko `admin`), rejestr logów zapytań RAG (`admin` / `hr`) oraz przełącznik trybu ciemnego i jasnego.

---

## 1. Pobranie projektu na nowym komputerze

Projekt można pobrać za pomocą programu `git` albo bezpośrednio jako archiwum ZIP z GitHuba.

### Opcja A: Pobranie przez Git (Windows / Linux)
Jeżeli nie masz jeszcze zainstalowanego Gita:
- **Windows (PowerShell)**: `winget install --id Git.Git -e` (po instalacji otwórz nowe okno terminala)
- **Linux (Ubuntu/Debian)**: `sudo apt update && sudo apt install -y git`

Sklonowanie repozytorium i wejście do katalogu projektu:
```bash
git clone https://github.com/krwy2003/officepulse-ai.git
cd officepulse-ai
```

### Opcja B: Pobranie paczki ZIP (bez Gita)
1. Wejdź na stronę `https://github.com/krwy2003/officepulse-ai`.
2. Kliknij przycisk **Code** -> **Download ZIP**.
3. Rozpakuj archiwum i otwórz terminal w rozpakowanym folderze `officepulse-ai-main`.

---

## 2. Instalacja i uruchomienie przez Docker Compose (zalecane)

To najprostszy sposób uruchomienia pełnej wersji systemu na osobnym komputerze — Docker automatycznie pobierze i połączy bazę `PostgreSQL 16 + pgvector`, lokalny serwer `Ollama`, backend `FastAPI` oraz frontend `React`.

### Przygotowanie Dockera na systemie Windows
1. Zainstaluj **Docker Desktop** ze strony https://www.docker.com/products/docker-desktop/ lub poleceniem w PowerShellu:
   ```powershell
   winget install --id Docker.DockerDesktop -e
   ```
2. **Uruchom aplikację Docker Desktop** z menu Start i poczekaj kilkanaście sekund, aż silnik Dockera przejdzie w stan gotowości (w razie potrzeby włącz obsługę WSL 2, jeśli instalator o to poprosi).

### Przygotowanie Dockera na systemie Linux (Ubuntu / Debian)
1. Zainstaluj Docker Engine wraz z wtyczką Compose:
   ```bash
   sudo apt update
   sudo apt install -y ca-certificates curl
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER
   ```
2. Wyloguj się i zaloguj ponownie (lub wpisz `newgrp docker`), aby działać bez `sudo`, i upewnij się, że usługa działa:
   ```bash
   sudo systemctl enable --now docker
   ```

### Uruchomienie aplikacji (Windows oraz Linux)
1. W katalogu projektu zbuduj i uruchom wszystkie kontenery w tle:
   ```bash
   docker compose up -d --build
   ```
2. Przy pierwszym starcie kontener `officepulse-ollama` **automatycznie pobierze w tle** lokalne modele AI (`all-minilm` do wektorów oraz lekki model czatu `llama3.2:1b`). Jeśli zechcesz ręcznie pobrać większy model (np. `llama3.2`), możesz wykonać:
   ```bash
   docker exec -it officepulse-ollama ollama pull llama3.2
   ```

3. Otwórz przeglądarkę internetową:
   - **Aplikacja webowa (Frontend)**: `http://localhost:3000`
   - **Dokumentacja Swagger API (Backend)**: `http://localhost:8000/docs`

4. Aby zatrzymać kontenery po zakończeniu pracy:
   ```bash
   docker compose down
   ```

---

## 3. Uruchomienie lokalne bez Dockera (tryb deweloperski / testowy)

Jeśli na danym komputerze nie chcesz instalować Dockera, możesz uruchomić backend (z bazą w pamięci `memory://`) oraz frontend bezpośrednio w systemie. Wymagane są: **Python 3.11+** oraz **Node.js 20+**.

### Na systemie Windows (PowerShell)
1. **Terminal 1 — Backend FastAPI**:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   $env:DATABASE_URL="memory://"
   $env:OLLAMA_BASE_URL="disabled"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
   ```
2. **Terminal 2 — Frontend React**:
   *(W Windows PowerShell używamy `npm.cmd`, aby ominąć blokadę skryptów `ExecutionPolicy` dla `npm.ps1`)*
   ```powershell
   cd frontend
   npm.cmd install
   npm.cmd run dev
   ```
3. Otwórz w przeglądarce adres `http://localhost:5173`.

### Na systemie Linux (Bash)
1. **Terminal 1 — Backend FastAPI**:
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   export DATABASE_URL="memory://"
   export OLLAMA_BASE_URL="disabled"
   uvicorn app.main:app --reload --port 8000
   ```
2. **Terminal 2 — Frontend React**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
3. Otwórz w przeglądarce adres `http://localhost:5173`.

### Uruchomienie testów automatycznych backendu
```bash
# Windows (PowerShell, w folderze backend):
.\.venv\Scripts\python.exe -m pytest -v

# Linux (Bash, w folderze backend z aktywnym .venv):
pytest -v
```

---

## 4. Konta startowe i logowanie

Przy pierwszym uruchomieniu baza danych jest automatycznie zasilana przykładowymi dokumentami (`seed_docs/`) z przypisanymi kategoriami, zgłoszeniami wsparcia z komentarzem, wiadomościami w komunikatorze oraz trzema kontami testowymi:

- **Pracownik / Inżynier (`employee`)**: login `pracownik`, hasło `demo123` (czat AI, czat zespołu, odczyt bazy wiedzy, własne zgłoszenia i komentarze)
- **HR / Content Manager (`hr`)**: login `hr`, hasło `hr123` (zarządzanie bazą wiedzy i kategoriami, statusami zgłoszeń, moderacja komentarzy i logi — **bez dostępu do zakładki Użytkownicy**)
- **Administrator IT (`admin`)**: login `admin`, hasło `admin123` (pełny dostęp administracyjny, w tym wyłączny dostęp do zakładki **Użytkownicy**, moderacja czatu zespołu i zarządzanie kontami)

Możesz również utworzyć nowe konto w zakładce **Rejestracja** na ekranie startowym, wybierając grupę użytkowników (`Pracownik / Inżynier`, `HR / Content Manager` lub `Administrator IT`). System waliduje poprawność wszystkich pól formularza (RegEx, długość i format adresu e-mail) oraz blokuje duplikaty loginów i adresów e-mail (bez względu na wielkość liter).

---

## 5. Architektura i główne endpointy API

![Schemat blokowy komponentów OfficePulse AI](docs/architecture-diagram.svg)

### Moduły systemu
- **`frontend`**: React + TypeScript + Vite (serwowany przez Nginx w kontenerze) — czat AI (Multi-turn + filtr kategorii), komunikator zespołu (kanały, rozmowy 1-na-1, powiadomienia i statusy `Sent` / `Seen`), baza wiedzy z kategoriami, zgłoszenia z wątkami komentarzy, zarządzanie użytkownikami (`admin`) oraz logi zapytań (`admin` / `hr`).
- **`backend`**: FastAPI (Python) — REST API + WebSocket, walidacja RegEx, autoryzacja RBAC (`employee`, `hr`, `admin`), chunking dokumentów (`.md`, `.txt`, `.pdf`), hybrydowy pipeline Multi-turn RAG z modelem Ollama oraz obsługa komunikatora i powiadomień.
- **`db`**: PostgreSQL 16 + `pgvector` (indeks HNSW) — przechowywanie dokumentów z kategoriami, wektorów 384D, użytkowników, sesji czatu AI, zgłoszeń, komentarzy, wiadomości zespołu, potwierdzeń odczytu (`team_message_reads`) oraz logów.
- **`ollama`**: Lokalny serwer modeli językowych i wektorowych (`llama3.2:1b`, `all-minilm` — pobierane automatycznie przy starcie).

### Zestawienie endpointów FastAPI
- **System**: `GET /health`
- **Uwierzytelnianie (`Auth`)**: `POST /auth/login`, `POST /auth/register`, `GET /auth/me`
- **Czat AI RAG (`Chat`)**: `POST /chat`, `GET /chat/suggestions?limit=4&category=...`, `WS /ws/chat`, `GET /sessions/{session_id}`
- **Czat zespołu (`Team Chat`)**: `GET /team-chat/users`, `GET /team-chat/messages`, `POST /team-chat/messages`, `DELETE /team-chat/messages/{message_id}`, `GET /team-chat/unread`, `POST /team-chat/read`
- **Dokumenty (`Documents CRUD`)**: `POST /documents`, `POST /documents/text`, `GET /documents?category=...`, `GET /documents/{doc_id}`, `PUT /documents/{doc_id}`, `DELETE /documents/{doc_id}`
- **Zgłoszenia i komentarze (`Tickets CRUD`)**: `POST /tickets`, `GET /tickets`, `GET /tickets/{ticket_id}`, `PUT /tickets/{ticket_id}`, `PATCH /tickets/{ticket_id}`, `DELETE /tickets/{ticket_id}`, `GET /tickets/{ticket_id}/comments`, `POST /tickets/{ticket_id}/comments`, `DELETE /tickets/{ticket_id}/comments/{comment_id}`
- **Użytkownicy (`Users CRUD`, wyłącznie rola Admin)**: `POST /users`, `GET /users`, `GET /users/{user_id}`, `PUT /users/{user_id}`, `DELETE /users/{user_id}`
- **Logi zapytań (`Audit CRUD`, rola Admin / HR)**: `GET /logs`, `DELETE /logs/{log_id}`, `DELETE /logs`
