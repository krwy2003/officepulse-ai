# OfficePulse AI — Wersja MVP

Lokalny asystent AI (RAG) pomagający firmom Tech/IT oraz nowoczesnym biurom w zarządzaniu wiedzą, onboardingiem oraz redukcją powtarzalnych zgłoszeń do HR/IT.

> Szczegółowy opis struktury plików, podziału na moduły oraz diagramy blokowe/UML/ERD znajdują się w pliku [ARCHITECTURE.md](ARCHITECTURE.md) (wraz z grafiką [docs/architecture-diagram.svg](docs/architecture-diagram.svg)).

## Architektura i moduły (Docker Compose)
- **Frontend (`frontend`)**: React + TypeScript + Vite (serwowany przez Nginx w kontenerze) — czat z asystentem, zarządzanie bazą wiedzy, system ticketów oraz podgląd statusu modułów.
- **Backend (`backend`)**: FastAPI (Python) — REST API + WebSocket (`/ws/chat`), chunking dokumentów (`.md`, `.txt`, `.pdf`), generowanie osadzeń wektorowych i pipeline RAG.
- **Baza danych (`db`)**: PostgreSQL 16 + `pgvector` — przechowywanie wektorów (`document_chunks`), rejestru dokumentów (`documents`), historii sesji (`chat_sessions`, `chat_messages`), logów zapytań (`query_logs`) oraz ticketów (`support_tickets`).
- **Silnik AI (`ollama`)**: Lokalny serwer LLM Ollama (z automatycznym trybem fallback w backendzie, gdy model nie został jeszcze pobrany).

## Endpointy API (FastAPI — Auth, RBAC & Pełny CRUD)
- **System**: `GET /health` — status backendu, połączenia z PostgreSQL/pgvector oraz dostępności Ollama.
- **Uwierzytelnianie (`Auth`)**:
  - `POST /auth/login` — logowanie (`pracownik / demo123`, `admin / admin123`, `hr / hr123`)
  - `POST /auth/register` — rejestracja nowego konta pracownika
  - `GET /auth/me` — pobranie i weryfikacja zalogowanego profilu
- **Czat RAG (`Chat`)**:
  - `POST /chat`, `WS /ws/chat`, `GET /sessions/{session_id}`
- **Dokumenty — pełny CRUD (`Documents`)**:
  - `POST /documents` (plik `.md`/`.pdf`/`.txt`) oraz `POST /documents/text` (edytor) — *Create*
  - `GET /documents` oraz `GET /documents/{doc_id}` (treść + chunki wektorowe) — *Read*
  - `PUT /documents/{doc_id}` (edycja + automatyczna re-indeksacja wektorów w `pgvector`) — *Update*
  - `DELETE /documents/{doc_id}` (usunięcie wraz z kaskadowym usunięciem wektorów) — *Delete*
- **Zgłoszenia — pełny CRUD (`Tickets`)**:
  - `POST /tickets`, `GET /tickets`, `GET /tickets/{ticket_id}`, `PUT /tickets/{ticket_id}`, `PATCH /tickets/{ticket_id}`, `DELETE /tickets/{ticket_id}`
- **Użytkownicy — pełny CRUD (`Users`, rola Admin)**:
  - `POST /users`, `GET /users`, `GET /users/{user_id}`, `PUT /users/{user_id}`, `DELETE /users/{user_id}`
- **Audyt logów (`Logs`, rola Admin)**:
  - `GET /logs`, `DELETE /logs/{log_id}`, `DELETE /logs`

## Uruchomienie (Docker Compose)
```bash
docker compose up --build
```
Po uruchomieniu:
- Frontend: `http://localhost:3000`
- Backend API / Swagger: `http://localhost:8000/docs`
- Opcjonalne pobranie modeli w Ollama:
```bash
docker exec -it officepulse-ollama ollama pull llama3.2
docker exec -it officepulse-ollama ollama pull all-minilm
```

## Uruchomienie lokalne (tryb deweloperski / testowy)
Backend (z bazą w pamięci `memory://` lub lokalnym PostgreSQL):
```bash
cd backend
pip install -r requirements.txt
set DATABASE_URL=memory://
uvicorn app.main:app --reload --port 8000
```
Frontend:
```bash
cd frontend
npm install
npm run dev
```
