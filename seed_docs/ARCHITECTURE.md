# Dokumentacja Architektury, Funkcjonalności i Struktury Kodu — OfficePulse AI

Ten dokument opisuje modułowy podział kodu źródłowego aplikacji **OfficePulse AI**, jej główne funkcjonalności, uprawnienia ról (RBAC) oraz relacje między komponentami w formie graficznej (SVG) i diagramów UML/ERD (Mermaid).

---

## 1. Graficzne schematy architektury oraz funkcjonalności

### 1.1. Schemat blokowy architektury i komponentów kodu
![Schemat blokowy komponentów OfficePulse AI](docs/architecture-diagram.svg)

Aplikacja jest podzielona na **cztery wyraźnie odseparowane warstwy**:
1. **Warstwa prezentacji (`frontend/src/`)** — aplikacja React + TypeScript podzielona na niezależne foldery funkcjonalne (`features/*`) oraz wspólny szkielet układu (`components/layout/*`) z paskiem powiadomień o nowych wiadomościach i przełącznikiem motywu (ciemny/jasny).
2. **Warstwa kontrolerów API (`backend/app/routers/` i `schemas/`)** — moduły `APIRouter` FastAPI odpowiadające pojedynczym obszarom domenowym wraz z walidacją danych wejściowych/wyjściowych Pydantic.
3. **Warstwa logiki biznesowej i AI (`backend/app/services/`)** — hybrydowy potok RAG z pamięcią kontekstu rozmowy (Multi-turn chat) i filtrowaniem kategorii, ekstrakcja tekstu, chunking z zakładką (overlapping), osadzenia wektorowe 384D, budowa promptu LLM, rekomendacja zespołu wsparcia oraz uwierzytelnianie RBAC (`employee`, `hr`, `admin`).
4. **Warstwa dostępu do danych (`backend/app/repositories/`)** — repozytoria obsługujące relacyjno-wektorową bazę `PostgreSQL 16 + pgvector` (indeks HNSW) oraz `MemoryStore` wykorzystywany w testach automatycznych `pytest`.

### 1.2. Schemat funkcjonalności programu i ról użytkowników (RBAC)
![Schemat funkcjonalności i uprawnień OfficePulse AI](docs/features-diagram.svg)

---

## 2. Drzewo plików i podział odpowiedzialności

```text
officepulse-ai/
├── docker-compose.yml               # Orkiestracja kontenerów: db, ollama, backend, frontend
├── ARCHITECTURE.md                  # Dokumentacja architektury, funkcji i diagramy UML/ERD
├── README.md                        # Opis funkcjonalności, instrukcja instalacji i endpointy API
├── docs/
│   ├── architecture-diagram.svg     # Graficzny schemat blokowy warstw i połączeń modułów
│   └── features-diagram.svg         # Graficzny schemat funkcjonalności i ról użytkowników
├── db/
│   └── init.sql                     # Inicjalny schemat PostgreSQL 16 + rozszerzenie pgvector
├── seed_docs/                       # Startowe dokumenty Markdown ładowane do bazy wiedzy
│   ├── ARCHITECTURE.md
│   ├── kubernetes-access.md
│   ├── microservice-migration.md
│   └── onboarding-org-contacts.md
│
├── backend/                         # Serwer API (Python / FastAPI)
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── tests/
│   │   └── test_api.py              # Testy integracyjne Auth, RBAC, Multi-turn RAG, Komentarzy i Czatu
│   └── app/
│       ├── main.py                  # Punkt wejścia FastAPI, CORS, lifespan i rejestracja routerów
│       ├── config.py                # Konfiguracja środowiska (Pydantic BaseSettings)
│       ├── dependencies.py          # Współdzielona instancja repozytorium danych (store)
│       ├── schemas/                 # Modele danych (DTO) podzielone na domeny
│       │   ├── auth.py              # UserInfo, LoginRequest, RegisterRequest, LoginResponse
│       │   ├── chat.py              # ChatRequest (+ category), ChatResponse, SourceChunk
│       │   ├── team_chat.py         # ColleagueInfo, TeamMessageInfo (Sent/Seen), UnreadSummary
│       │   ├── documents.py         # DocumentInfo (+ category), DocumentDetail, DocumentUpdate
│       │   ├── tickets.py           # TicketInfo (+ comment_count), TicketCommentCreate/Info
│       │   └── system.py            # HealthResponse, ServiceStatus, QueryLogInfo
│       ├── routers/                 # Endpointy HTTP/WebSocket pogrupowane wg funkcji
│       │   ├── system.py            # GET /health
│       │   ├── auth.py              # POST /auth/login, POST /auth/register, GET /auth/me
│       │   ├── chat.py              # POST /chat, GET /chat/suggestions, WS /ws/chat, GET /sessions/{id}
│       │   ├── team_chat.py         # Komunikator pracowników (/messages, /users, /unread, /read)
│       │   ├── documents.py         # CRUD dokumentów + filtrowanie po kategoriach (/documents)
│       │   ├── tickets.py           # CRUD zgłoszeń oraz wątków komentarzy (/tickets/{id}/comments)
│       │   ├── users.py             # CRUD użytkowników (/users — wyłącznie rola Admin)
│       │   └── logs.py              # Przegląd i usuwanie logów zapytań (/logs — rola Admin / HR)
│       ├── services/                # Logika biznesowa, bezpieczeństwo i potok AI/RAG
│       │   ├── auth.py              # Hashowanie SHA-256, tokeny HMAC-SHA256, strażnicy RBAC
│       │   ├── chunking.py          # Odczyt plików PDF/MD/TXT i dzielenie na fragmenty z zakładką
│       │   ├── embeddings.py        # Generowanie wektorów 384D przez Ollama lub lokalny fallback
│       │   ├── llm.py               # Komunikacja z Ollama (/api/chat z historią sesji) i dobór działu
│       │   ├── rag.py               # Hybrydowy RAG, pamięć rozmowy (Multi-turn) i sugestie pytań
│       │   └── seeder.py            # Automatyczna migracja tabel, kategorie i indeksacja seed_docs
│       └── repositories/            # Warstwa trwałości danych (wzorzec Repository)
│           ├── __init__.py          # Fabryka create_store() wybierająca silnik bazy
│           ├── postgres_store.py    # Implementacja SQL + wyszukiwanie cosinusowe pgvector (HNSW)
│           └── memory_store.py      # Implementacja w pamięci RAM dla szybkich testów pytest
│
└── frontend/                        # Interfejs webowy (React 18 + TypeScript + Vite)
    ├── Dockerfile
    ├── nginx.conf                   # Konfiguracja reverse-proxy (/api -> backend:8000)
    └── src/
        ├── main.tsx                 # Punkt montowania drzewa React
        ├── App.tsx                  # Koordynator sesji, powiadomień o wiadomościach, motywu i zakładek
        ├── index.css                # Monochromatyczny arkusz stylów (tryb ciemny oraz jasny)
        ├── types/
        │   └── index.ts             # Wspólne interfejsy TypeScript, listy działów, kategorii i kanałów
        ├── api/
        │   └── client.ts            # Konfiguracja adresu API i nagłówków autoryzacji Bearer
        ├── components/
        │   └── layout/              # Wspólne elementy układu strony
        │       ├── Sidebar.tsx      # Pasek boczny z nawigacją i plakietką nieprzeczytanych wiadomości
        │       └── Topbar.tsx       # Nagłówek aktywnej sekcji i przełącznik motywu
        └── features/                # Moduły funkcjonalne interfejsu użytkownika
            ├── auth/
            │   └── AuthScreen.tsx   # Logowanie i rejestracja z walidacją RegEx i wyborem roli
            ├── chat/
            │   └── ChatSection.tsx  # Czat AI (filtr kategorii, „Nowa rozmowa”, sugestie, źródła)
            ├── team_chat/
            │   └── TeamChatSection.tsx # Czat zespołu (kanały, rozmowy 1-na-1, liczniki, Sent/Seen)
            ├── documents/
            │   ├── DocumentsSection.tsx # Wgrywanie plików z kategorią, filtr działów i tabela CRUD
            │   └── DocumentModals.tsx   # Okna modalne podglądu i tworzenia/edycji dokumentu
            ├── tickets/
            │   ├── TicketsSection.tsx       # Filtrowanie i tabela zgłoszeń wsparcia
            │   ├── TicketModal.tsx          # Okno modalne dodawania i edycji zgłoszenia
            │   └── TicketCommentsModal.tsx  # Okno wątku dyskusji / komentarzy pod zgłoszeniem
            ├── users/
            │   ├── UsersSection.tsx     # Tabela zarządzania kontami (panel Admina)
            │   └── UserModal.tsx        # Okno modalne tworzenia i edycji użytkownika
            └── logs/
                └── LogsSection.tsx      # Tabela audytu zapytań RAG i czyszczenia logów
```

---

## 3. Diagram klas i modułów (UML Class Diagram)

Poniższy diagram UML prezentuje zależności między warstwą routerów, serwisów domenowych oraz repozytoriami danych.

```mermaid
classDiagram
    direction TB

    class FastAPIApp {
        +lifespan()
        +include_router()
    }

    class AuthRouter {
        +login(LoginRequest) LoginResponse
        +register(RegisterRequest) LoginResponse
        +auth_me() UserInfo
    }

    class ChatRouter {
        +get_chat_suggestions(limit, category) list~str~
        +chat(ChatRequest) ChatResponse
        +websocket_chat(WebSocket)
        +get_session_history(session_id) list~ChatMessageInfo~
    }

    class TeamChatRouter {
        +list_colleagues() list~ColleagueInfo~
        +list_team_messages(channel, direct_with) list~TeamMessageInfo~
        +send_team_message(TeamMessageCreate) TeamMessageInfo
        +delete_team_message(message_id) dict
        +get_unread_messages() UnreadSummary
        +mark_messages_as_read(MarkReadRequest) dict
    }

    class DocumentsRouter {
        +upload_document(file, title, author, category) DocumentUploadResponse
        +create_document_from_text(DocumentTextCreate) DocumentUploadResponse
        +list_documents(category) list~DocumentInfo~
        +get_document(doc_id) DocumentDetail
        +update_document(doc_id, DocumentUpdate) DocumentInfo
        +delete_document(doc_id) dict
    }

    class TicketsRouter {
        +create_ticket(TicketCreate) TicketInfo
        +list_tickets() list~TicketInfo~
        +update_ticket(ticket_id, TicketUpdate) TicketInfo
        +update_ticket_status(ticket_id, TicketStatusUpdate) TicketInfo
        +delete_ticket(ticket_id) dict
        +list_ticket_comments(ticket_id) list~TicketCommentInfo~
        +add_ticket_comment(ticket_id, TicketCommentCreate) TicketCommentInfo
        +delete_ticket_comment(ticket_id, comment_id) dict
    }

    class UsersRouter {
        +list_users() list~UserInfo~
        +create_user_endpoint(UserCreateRequest) UserInfo
        +update_user_endpoint(user_id, UserUpdateRequest) UserInfo
        +delete_user_endpoint(user_id) dict
    }

    class LogsRouter {
        +list_query_logs() list~QueryLogInfo~
        +delete_query_log(log_id) dict
        +clear_query_logs() dict
    }

    class AuthService {
        +hash_password(password) str
        +verify_password(password, hash) bool
        +create_access_token(UserInfo) str
        +get_current_user() UserInfo
        +require_admin() UserInfo
        +require_content_manager() UserInfo
    }

    class RAGService {
        +process_chat(query, session_id, category) ChatResponse
        +build_random_suggestions(limit, category) list~str~
    }

    class ChunkingService {
        +extract_text_from_file(bytes, filename) str
        +chunk_text(text, size, overlap) list~str~
    }

    class EmbeddingsService {
        +get_embedding(text) list~float~
        +fallback_embedding(text, dim) list~float~
    }

    class LLMService {
        +generate_answer(query, chunks, history) tuple~str, str~
        +infer_support_team(query) SupportSuggestion
        +check_ollama_health() tuple~str, str~
    }

    class StoreRepository {
        <<interface>>
        +ensure_schema_and_seed()
        +list_users() list~UserInfo~
        +create_document(..., category) DocumentInfo
        +search_chunks(embedding, top_k, category) list~SourceChunk~
        +create_ticket(...) TicketInfo
        +list_ticket_comments(ticket_id) list~TicketCommentInfo~
        +list_team_messages(channel, direct_with) list~TeamMessageInfo~
        +mark_team_messages_read(reader, channel, direct_with) int
        +get_unread_team_summary(username) UnreadSummary
        +log_query(...)
    }

    class PostgresStore {
        -str dsn
        +_polacz() Connection
    }

    class MemoryStore {
        -dict documents
        -list chunks
        -dict users
        -list tickets
        -list ticket_comments
        -list team_messages
        -dict team_message_reads
    }

    FastAPIApp --> AuthRouter
    FastAPIApp --> ChatRouter
    FastAPIApp --> TeamChatRouter
    FastAPIApp --> DocumentsRouter
    FastAPIApp --> TicketsRouter
    FastAPIApp --> UsersRouter
    FastAPIApp --> LogsRouter

    AuthRouter --> AuthService
    AuthRouter --> StoreRepository
    TeamChatRouter --> AuthService
    TeamChatRouter --> StoreRepository
    UsersRouter --> AuthService
    UsersRouter --> StoreRepository
    TicketsRouter --> AuthService
    TicketsRouter --> StoreRepository
    LogsRouter --> AuthService
    LogsRouter --> StoreRepository

    ChatRouter --> AuthService
    ChatRouter --> RAGService
    DocumentsRouter --> AuthService
    DocumentsRouter --> ChunkingService
    DocumentsRouter --> EmbeddingsService
    DocumentsRouter --> StoreRepository

    RAGService --> EmbeddingsService
    RAGService --> LLMService
    RAGService --> StoreRepository

    StoreRepository <|.. PostgresStore
    StoreRepository <|.. MemoryStore
```

---

## 4. Przepływ komponentów Frontend ↔ Backend (Schemat blokowy)

```mermaid
flowchart LR
    subgraph UI["Frontend React (src/)"]
        App["App.tsx (Sesja + Powiadomienia)"]
        AuthUI["features/auth/AuthScreen.tsx"]
        ChatUI["features/chat/ChatSection.tsx"]
        TeamUI["features/team_chat/TeamChatSection.tsx"]
        DocsUI["features/documents/DocumentsSection.tsx"]
        TicketsUI["features/tickets/TicketsSection.tsx + CommentsModal"]
        UsersUI["features/users/UsersSection.tsx"]
        LogsUI["features/logs/LogsSection.tsx"]
        Client["api/client.ts"]

        App --> AuthUI
        App --> ChatUI
        App --> TeamUI
        App --> DocsUI
        App --> TicketsUI
        App --> UsersUI
        App --> LogsUI
        App & AuthUI & ChatUI & TeamUI & DocsUI & TicketsUI & UsersUI & LogsUI --> Client
    end

    subgraph API["Backend FastAPI (app/)"]
        RAuth["routers/auth.py"]
        RChat["routers/chat.py"]
        RTeam["routers/team_chat.py"]
        RDocs["routers/documents.py"]
        RTickets["routers/tickets.py"]
        RUsers["routers/users.py"]
        RLogs["routers/logs.py"]
        RAG["services/rag.py"]
        Repo["repositories/postgres_store.py"]
    end

    subgraph Infra["Kontenery Infrastruktury"]
        PG[("PostgreSQL 16 + pgvector")]
        Ollama[["Ollama LLM (llama3.2:1b + all-minilm)"]]
    end

    Client -->|"/api/auth/*"| RAuth
    Client -->|"/api/chat, /suggestions"| RChat
    Client -->|"/api/team-chat/messages, /unread, /read"| RTeam
    Client -->|"/api/documents/*"| RDocs
    Client -->|"/api/tickets/*, /comments"| RTickets
    Client -->|"/api/users/*"| RUsers
    Client -->|"/api/logs/*"| RLogs

    RChat --> RAG
    RAuth & RTeam & RDocs & RTickets & RUsers & RLogs --> Repo
    RAG --> Repo
    RAG -->|"Embedding + Multi-turn Chat"| Ollama
    RDocs -->|"Embedding"| Ollama
    Repo -->|"SQL + HNSW Cosine"| PG
```

---

## 5. Diagramy sekwencji głównych procesów (UML Sequence)

### 5.1. Czat AI: Multi-turn RAG, filtrowanie kategorii i obsługa brakującej wiedzy

```mermaid
sequenceDiagram
    actor U as Pracownik / Admin
    participant UI as ChatSection.tsx
    participant Router as routers/chat.py
    participant RAG as services/rag.py
    participant Emb as services/embeddings.py
    participant DB as PostgresStore (pgvector)
    participant LLM as services/llm.py (Ollama)

    U->>UI: Wybiera kategorię i zadaje pytanie (lub dopytanie)
    UI->>Router: POST /api/chat {query, session_id, category}
    Router->>RAG: process_chat(query, session_id, category)
    RAG->>DB: get_session_messages(session_id) (ostatnie 6 wiadomości)
    RAG->>Emb: get_embedding(query)
    Emb-->>RAG: wektor 384D
    RAG->>DB: search_chunks(wektor, top_k=4, category) + dopasowanie słów kluczowych
    opt Krótkie dopytanie (<= 7 słów) bez bezpośredniego trafienia
        RAG->>Emb: get_embedding(poprzednie_pytanie + query)
        RAG->>DB: ponowne search_chunks z kontekstem poprzedniej tury
    end
    DB-->>RAG: dopasowane fragmenty + similarity

    alt Dopasowanie >= próg (0.22)
        RAG->>LLM: generate_answer(query, relevant_chunks, history)
        LLM-->>RAG: odpowiedź z uwzględnieniem historii rozmowy
        RAG->>DB: add_message() + log_query()
        RAG-->>UI: ChatResponse (answer + sources z kategorią)
        UI-->>U: Wyświetla odpowiedź i cytowane dokumenty
    else Brak wiedzy w wybranej kategorii / bazie
        RAG->>LLM: infer_support_team(query)
        LLM-->>RAG: rekomendowany dział (np. DevOps / HR / Helpdesk)
        RAG->>DB: add_message() + log_query(used_fallback=true)
        RAG-->>UI: ChatResponse (missing_knowledge=true, support_suggestion)
        UI-->>U: Proponuje kontakt i przycisk "Utwórz zgłoszenie"
    end
```

### 5.2. Czat zespołu: Powiadomienia o nowej wiadomości oraz status `Sent` / `Seen`

```mermaid
sequenceDiagram
    actor A as Nadawca (np. pracownik)
    participant UIA as TeamChatSection (Nadawca)
    participant API as routers/team_chat.py
    participant DB as PostgresStore
    participant AppB as App.tsx / TeamChatSection (Odbiorca)
    actor B as Odbiorca (np. admin)

    A->>UIA: Wysyła wiadomość prywatną lub na kanał
    UIA->>API: POST /api/team-chat/messages {recipient_username, content}
    API->>DB: create_team_message(is_read=false)
    DB-->>UIA: TeamMessageInfo (is_read=false)
    UIA-->>A: Wyświetla status "Sent" pod wiadomością

    loop Co 5 sekund w tle
        AppB->>API: GET /api/team-chat/unread
        API->>DB: get_unread_team_summary(odbiorca)
        DB-->>AppB: UnreadSummary (total_unread > 0, latest_messages)
    end
    AppB-->>B: Pasek powiadomienia + plakietka licznika + tytuł "(N) OfficePulse AI"

    B->>AppB: Klika "Otwórz czat" i wchodzi w rozmowę
    AppB->>API: POST /api/team-chat/read {direct_with / channel}
    API->>DB: mark_team_messages_read() -> is_read=true, read_at=NOW()
    DB-->>AppB: marked_read >= 1 (powiadomienie znika)

    UIA->>API: GET /api/team-chat/messages (odświeżenie rozmowy)
    API-->>UIA: TeamMessageInfo (is_read=true, read_at, seen_by)
    UIA-->>A: Zmienia status pod wiadomością z "Sent" na "Seen · HH:MM"
```

---

## 6. Fizyczny schemat bazy danych (ERD)

```mermaid
erDiagram
    USERS {
        uuid id PK
        varchar username UK
        varchar email UK
        varchar full_name
        varchar role "employee | hr | admin"
        varchar department
        varchar password_hash
        timestamptz created_at
    }

    DOCUMENTS {
        uuid id PK
        varchar title
        varchar filename
        varchar author
        varchar category "Ogólne | IT / Helpdesk | DevOps | HR | Onboarding | Bezpieczeństwo"
        varchar source_path
        varchar content_type
        text raw_content
        varchar status
        int chunk_count
        timestamptz created_at
        timestamptz updated_at
    }

    DOCUMENT_CHUNKS {
        uuid id PK
        uuid document_id FK
        int chunk_index
        text content
        vector_384 embedding "HNSW cosine"
        jsonb metadata
        timestamptz created_at
    }

    CHAT_SESSIONS {
        varchar session_id PK
        timestamptz created_at
        timestamptz last_active_at
    }

    CHAT_MESSAGES {
        uuid id PK
        varchar session_id FK
        varchar role "user | assistant"
        text content
        jsonb sources
        timestamptz created_at
    }

    SUPPORT_TICKETS {
        uuid id PK
        varchar session_id
        varchar title
        text description
        varchar target_team
        varchar priority "low | medium | high"
        varchar status "open | in_progress | resolved"
        varchar created_by
        timestamptz created_at
    }

    TICKET_COMMENTS {
        uuid id PK
        uuid ticket_id FK
        varchar author_username
        varchar author_name
        varchar author_role
        text content
        timestamptz created_at
    }

    TEAM_MESSAGES {
        uuid id PK
        varchar channel "ogólny | DevOps | HR | direct..."
        varchar sender_username
        varchar sender_name
        varchar recipient_username "NULL dla kanałów"
        text content
        boolean is_read
        timestamptz read_at
        timestamptz created_at
    }

    TEAM_MESSAGE_READS {
        uuid message_id PK, FK
        varchar reader_username PK
        timestamptz read_at
    }

    QUERY_LOGS {
        uuid id PK
        varchar session_id
        text query
        int matched_chunks
        float top_similarity
        boolean used_fallback
        int latency_ms
        timestamptz created_at
    }

    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "zawiera wektory"
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : "pamięć Multi-turn"
    SUPPORT_TICKETS ||--o{ TICKET_COMMENTS : "posiada wątek komentarzy"
    TEAM_MESSAGES ||--o{ TEAM_MESSAGE_READS : "status odczytania Seen"
```
