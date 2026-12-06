# Dokumentacja Architektury i Struktury Kodu — OfficePulse AI

Ten dokument opisuje modułowy podział kodu źródłowego aplikacji **OfficePulse AI**, odpowiedzialność poszczególnych pakietów oraz relacje między komponentami w formie graficznej (SVG) i diagramów UML/ERD (Mermaid).

---

## 1. Graficzny schemat blokowy architektury

![Schemat blokowy komponentów OfficePulse AI](docs/architecture-diagram.svg)

Aplikacja jest podzielona na **cztery wyraźnie odseparowane warstwy**:
1. **Warstwa prezentacji (`frontend/src/`)** — aplikacja React + TypeScript podzielona na niezależne foldery funkcjonalne (`features/*`) oraz wspólny szkielet układu (`components/layout/*`).
2. **Warstwa kontrolerów API (`backend/app/routers/` i `schemas/`)** — moduły `APIRouter` FastAPI odpowiadające pojedynczym obszarom domenowym wraz z walidacją danych wejściowych/wyjściowych Pydantic.
3. **Warstwa logiki biznesowej i AI (`backend/app/services/`)** — potok RAG (ekstrakcja tekstu, chunking, osadzenia wektorowe, budowa promptu LLM, rekomendacja zespołu wsparcia, losowanie proponowanych zapytań) oraz uwierzytelnianie RBAC.
4. **Warstwa dostępu do danych (`backend/app/repositories/`)** — repozytoria obsługujące relacyjno-wektorową bazę `PostgreSQL 16 + pgvector` (indeks HNSW) oraz `InMemoryStore` wykorzystywany w testach jednostkowych.

---

## 2. Drzewo plików i podział odpowiedzialności

```text
officepulse-ai/
├── docker-compose.yml               # Orkiestracja kontenerów: db, ollama, backend, frontend
├── ARCHITECTURE.md                  # Dokumentacja struktury kodu i diagramy UML (ten plik)
├── README.md                        # Instrukcja uruchomienia i lista endpointów API
├── docs/
│   └── architecture-diagram.svg     # Graficzny schemat blokowy połączeń między modułami
├── db/
│   └── init.sql                     # Inicjalny schemat bazy PostgreSQL + rozszerzenie pgvector
├── seed_docs/                       # Startowe dokumenty Markdown ładowane do bazy wiedzy
│   ├── kubernetes-access.md
│   ├── microservice-migration.md
│   └── onboarding-org-contacts.md
│
├── backend/                         # Serwer API (Python / FastAPI)
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── tests/
│   │   └── test_api.py              # Testy integracyjne Auth, RBAC, RAG oraz pełnego CRUD
│   └── app/
│       ├── main.py                  # Punkt wejścia FastAPI, CORS, lifespan i rejestracja routerów
│       ├── config.py                # Konfiguracja środowiska (Pydantic BaseSettings)
│       ├── dependencies.py          # Współdzielona instancja repozytorium danych (store)
│       ├── schemas/                 # Modele danych (DTO) podzielone na domeny
│       │   ├── auth.py              # UserInfo, LoginRequest, RegisterRequest, LoginResponse
│       │   ├── chat.py              # ChatRequest, ChatResponse, SourceChunk, SupportSuggestion
│       │   ├── documents.py         # DocumentInfo, DocumentDetail, DocumentTextCreate, DocumentUpdate
│       │   ├── tickets.py           # TicketCreate, TicketUpdate, TicketStatusUpdate, TicketInfo
│       │   └── system.py            # HealthResponse, ServiceStatus, QueryLogInfo
│       ├── routers/                 # Endpointy HTTP/WebSocket pogrupowane wg funkcji
│       │   ├── system.py            # GET /health
│       │   ├── auth.py              # POST /auth/login, POST /auth/register, GET /auth/me
│       │   ├── chat.py              # POST /chat, GET /chat/suggestions, WS /ws/chat, GET /sessions/{id}
│       │   ├── documents.py         # Pełny CRUD dokumentów (/documents, /documents/text)
│       │   ├── tickets.py           # Pełny CRUD zgłoszeń wsparcia (/tickets)
│       │   ├── users.py             # Pełny CRUD użytkowników (/users — wyłącznie rola Admin)
│       │   └── logs.py              # Przegląd i usuwanie logów zapytań (/logs — rola Admin / HR)
│       ├── services/                # Logika biznesowa, bezpieczeństwo i potok AI/RAG
│       │   ├── auth.py              # Hashowanie SHA-256, tokeny HMAC-SHA256, strażnicy RBAC
│       │   ├── chunking.py          # Odczyt plików PDF/MD/TXT i dzielenie na fragmenty z zakładką
│       │   ├── embeddings.py        # Generowanie wektorów 384D przez Ollama lub lokalny fallback
│       │   ├── llm.py               # Komunikacja z modelem Ollama i rekomendacja działu wsparcia
│       │   ├── rag.py               # Orkiestracja zapytania czatu i generator losowych pytań
│       │   └── seeder.py            # Automatyczna migracja tabel i indeksacja seed_docs przy starcie
│       └── repositories/            # Warstwa trwałości danych ( wzorzec Repository )
│           ├── __init__.py          # Fabryka create_store() wybierająca silnik bazy
│           ├── postgres_store.py    # Implementacja SQL + wyszukiwanie cosinusowe pgvector (HNSW)
│           └── memory_store.py      # Implementacja w pamięci RAM dla szybkich testów pytest
│
└── frontend/                        # Interfejs webowy (React 18 + TypeScript + Vite)
    ├── Dockerfile
    ├── nginx.conf                   # Konfiguracja reverse-proxy (/api -> backend:8000)
    └── src/
        ├── main.tsx                 # Punkt montowania drzewa React
        ├── App.tsx                  # Główny koordynator sesji, motywu i aktywnej zakładki
        ├── index.css                # Prosty arkusz stylów z obsługą trybu ciemnego/jasnego
        ├── types/
        │   └── index.ts             # Interfejsy TypeScript współdzielone między widokami
        ├── api/
        │   └── client.ts            # Konfiguracja adresu API i nagłówków autoryzacji Bearer
        ├── components/
        │   └── layout/              # Wspólne elementy układu strony
        │       ├── Sidebar.tsx      # Pasek boczny z nawigacją, nazwą użytkownika i wylogowaniem
        │       └── Topbar.tsx       # Nagłówek sekcji i przełącznik motywu (jasny/ciemny)
        └── features/                # Moduły funkcjonalne interfejsu użytkownika
            ├── auth/
            │   └── AuthScreen.tsx   # Logowanie i rejestracja z wyborem grupy uprawnień
            ├── chat/
            │   └── ChatSection.tsx  # Czat RAG, losowe sugestie pytań, źródła i tworzenie ticketu
            ├── documents/
            │   ├── DocumentsSection.tsx # Wgrywanie plików, wyszukiwanie i tabela dokumentów
            │   └── DocumentModals.tsx   # Okna modalne podglądu i tworzenia/edycji treści
            ├── tickets/
            │   ├── TicketsSection.tsx   # Filtrowanie i tabela zgłoszeń wsparcia
            │   └── TicketModal.tsx      # Okno modalne dodawania i edycji zgłoszenia
            ├── users/
            │   ├── UsersSection.tsx     # Tabela zarządzania kontami (panel Admina)
            │   └── UserModal.tsx        # Okno modalne tworzenia i edycji użytkownika
            └── logs/
                └── LogsSection.tsx      # Tabela audytu zapytań RAG i czyszczenia logów
```

---

## 3. Diagram klas i modułów (UML Class Diagram)

Poniższy diagram UML prezentuje zależności między warstwą routerów, serwisów domenowych, repozytoriami danych oraz głównymi modelami systemu.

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
        +get_chat_suggestions(limit) list~str~
        +chat(ChatRequest) ChatResponse
        +websocket_chat(WebSocket)
        +get_session_history(session_id) list~ChatMessageInfo~
    }

    class DocumentsRouter {
        +upload_document(file, title, author) DocumentUploadResponse
        +create_document_from_text(DocumentTextCreate) DocumentUploadResponse
        +list_documents() list~DocumentInfo~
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
        +process_chat(query, session_id) ChatResponse
        +build_random_suggestions(limit) list~str~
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
        +generate_answer(query, chunks) tuple~str, str~
        +infer_support_team(query) SupportSuggestion
        +check_ollama_health() tuple~str, str~
    }

    class StoreRepository {
        <<interface>>
        +ensure_schema_and_seed()
        +list_users() list~UserInfo~
        +create_document(...) DocumentInfo
        +search_chunks(embedding, top_k) list~SourceChunk~
        +create_ticket(...) TicketInfo
        +log_query(...)
    }

    class PostgresStore {
        -str dsn
        +_connect() Connection
    }

    class InMemoryStore {
        -dict documents
        -list chunks
        -dict users
        -list tickets
    }

    FastAPIApp --> AuthRouter
    FastAPIApp --> ChatRouter
    FastAPIApp --> DocumentsRouter
    FastAPIApp --> TicketsRouter
    FastAPIApp --> UsersRouter
    FastAPIApp --> LogsRouter

    AuthRouter --> AuthService
    AuthRouter --> StoreRepository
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
    StoreRepository <|.. InMemoryStore
```

---

## 4. Przepływ komponentów Frontend ↔ Backend (Schemat blokowy)

```mermaid
flowchart LR
    subgraph UI["Frontend React (src/)"]
        App["App.tsx"]
        AuthUI["features/auth/AuthScreen.tsx"]
        ChatUI["features/chat/ChatSection.tsx"]
        DocsUI["features/documents/DocumentsSection.tsx"]
        TicketsUI["features/tickets/TicketsSection.tsx"]
        UsersUI["features/users/UsersSection.tsx"]
        LogsUI["features/logs/LogsSection.tsx"]
        Client["api/client.ts"]

        App --> AuthUI
        App --> ChatUI
        App --> DocsUI
        App --> TicketsUI
        App --> UsersUI
        App --> LogsUI
        AuthUI & ChatUI & DocsUI & TicketsUI & UsersUI & LogsUI --> Client
    end

    subgraph API["Backend FastAPI (app/)"]
        RAuth["routers/auth.py"]
        RChat["routers/chat.py"]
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
    Client -->|"/api/documents/*"| RDocs
    Client -->|"/api/tickets/*"| RTickets
    Client -->|"/api/users/*"| RUsers
    Client -->|"/api/logs/*"| RLogs

    RChat --> RAG
    RAuth & RDocs & RTickets & RUsers & RLogs --> Repo
    RAG --> Repo
    RAG -->|"Embedding + Chat"| Ollama
    RDocs -->|"Embedding"| Ollama
    Repo -->|"SQL + HNSW Cosine"| PG
```

---

## 5. Diagram sekwencji procesu RAG i obsługi brakującej wiedzy (UML Sequence)

```mermaid
sequenceDiagram
    actor U as Pracownik / Admin
    participant UI as ChatSection.tsx
    participant Router as routers/chat.py
    participant RAG as services/rag.py
    participant Emb as services/embeddings.py
    participant DB as PostgresStore (pgvector)
    participant LLM as services/llm.py (Ollama)

    U->>UI: Wpisuje pytanie lub klika losową sugestię
    UI->>Router: POST /api/chat {query, session_id}
    Router->>RAG: process_chat(query, session_id)
    RAG->>Emb: get_embedding(query)
    Emb-->>RAG: wektor 384D
    RAG->>DB: search_chunks(wektor, top_k=4)
    DB-->>RAG: dopasowane fragmenty + similarity

    alt Dopasowanie >= próg (0.22)
        RAG->>LLM: generate_answer(query, relevant_chunks)
        LLM-->>RAG: odpowiedź kontekstowa + tryb (ollama/fallback)
        RAG->>DB: add_message() + log_query()
        RAG-->>UI: ChatResponse (answer + sources)
        UI-->>U: Wyświetla odpowiedź i cytowane dokumenty
    else Brak wiedzy w bazie (similarity < 0.22)
        RAG->>LLM: infer_support_team(query)
        LLM-->>RAG: rekomendowany dział (np. DevOps / HR / Helpdesk)
        RAG->>DB: add_message() + log_query(used_fallback=true)
        RAG-->>UI: ChatResponse (missing_knowledge=true, support_suggestion)
        UI-->>U: Proponuje kontakt i przycisk "Utwórz zgłoszenie"
    end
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
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : "przechowuje historię"
```
