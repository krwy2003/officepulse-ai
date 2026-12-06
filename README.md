# OfficePulse AI — Wersja MVP

Lokalny asystent AI (RAG) pomagający firmom Tech/IT oraz nowoczesnym biurom w zarządzaniu wiedzą, onboardingiem nowych pracowników oraz ograniczaniu powtarzalnych zgłoszeń do działów HR i IT.

Szczegółowy opis struktury katalogów, podziału kodu na moduły oraz diagramy blokowe/UML/ERD znajdują się w pliku [ARCHITECTURE.md](ARCHITECTURE.md) (wraz z grafiką [docs/architecture-diagram.svg](docs/architecture-diagram.svg)).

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

Przy pierwszym uruchomieniu baza danych jest automatycznie zasilana przykładowymi dokumentami (`seed_docs/`), zgłoszeniami wsparcia oraz trzema kontami testowymi:

- **Pracownik / Inżynier (`employee`)**: login `pracownik`, hasło `demo123` (czat, odczyt bazy wiedzy, własne zgłoszenia)
- **HR / Content Manager (`hr`)**: login `hr`, hasło `hr123` (zarządzanie bazą wiedzy, statusami zgłoszeń i logami — **bez dostępu do zakładki Użytkownicy**)
- **Administrator IT (`admin`)**: login `admin`, hasło `admin123` (pełny dostęp administracyjny, w tym wyłączny dostęp do zakładki **Użytkownicy** i manipulacji kontami)

Możesz również utworzyć nowe konto w zakładce **Rejestracja** na ekranie startowym, wybierając grupę użytkowników (`Pracownik / Inżynier`, `HR / Content Manager` lub `Administrator IT`). System waliduje poprawność wszystkich pól formularza (RegEx, długość i format adresu e-mail) oraz blokuje duplikaty loginów i adresów e-mail (bez względu na wielkość liter).

---

## 5. Architektura i główne endpointy API

### Moduły systemu
- **`frontend`**: React + TypeScript + Vite (serwowany przez Nginx w kontenerze) — czat z losowymi propozycjami zapytań, baza wiedzy, zgłoszenia, zarządzanie użytkownikami (tylko dla roli `admin`) oraz logi zapytań.
- **`backend`**: FastAPI (Python) — REST API + WebSocket, walidacja formularzy i blokada duplikatów kont/e-maili, autoryzacja RBAC (`employee`, `hr`, `admin`), chunking dokumentów (`.md`, `.txt`, `.pdf`) i hybrydowy pipeline RAG połączony z modelem Ollama (analiza dowolnych promptów użytkownika oraz syntetyzowanie odpowiedzi własnymi słowami bez cytowania całych plików).
- **`db`**: PostgreSQL 16 + `pgvector` (indeks HNSW) — przechowywanie dokumentów, wektorów, użytkowników (z unikalnym loginem i adresem e-mail), sesji czatu, zgłoszeń oraz logów.
- **`ollama`**: Lokalny serwer modeli językowych i wektorowych (`llama3.2:1b`, `all-minilm` — pobierane automatycznie przy starcie).

### Zestawienie endpointów FastAPI
- **System**: `GET /health`
- **Uwierzytelnianie (`Auth`)**: `POST /auth/login`, `POST /auth/register`, `GET /auth/me`
- **Czat RAG (`Chat`)**: `POST /chat`, `GET /chat/suggestions`, `WS /ws/chat`, `GET /sessions/{session_id}`
- **Dokumenty (`Documents CRUD`)**: `POST /documents`, `POST /documents/text`, `GET /documents`, `GET /documents/{doc_id}`, `PUT /documents/{doc_id}`, `DELETE /documents/{doc_id}`
- **Zgłoszenia (`Tickets CRUD`)**: `POST /tickets`, `GET /tickets`, `GET /tickets/{ticket_id}`, `PUT /tickets/{ticket_id}`, `PATCH /tickets/{ticket_id}`, `DELETE /tickets/{ticket_id}`
- **Użytkownicy (`Users CRUD`, wyłącznie rola Admin)**: `POST /users`, `GET /users`, `GET /users/{user_id}`, `PUT /users/{user_id}`, `DELETE /users/{user_id}`
- **Logi zapytań (`Audit CRUD`, rola Admin / HR)**: `GET /logs`, `DELETE /logs/{log_id}`, `DELETE /logs`
