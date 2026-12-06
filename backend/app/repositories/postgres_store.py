import json
from typing import Any, Optional

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.schemas import (
    ChatMessageInfo,
    DocumentChunkInfo,
    DocumentDetail,
    DocumentInfo,
    QueryLogInfo,
    SourceChunk,
    TicketInfo,
    UserInfo,
)
from app.services.auth import hash_password


# glowne repozytorium laczace sie z baza PostgreSQL oraz rozszerzeniem pgvector
class PostgresStore:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    # otwieramy polaczenie z baza i rejestrujemy obsluge typu vector
    def _polacz(self) -> psycopg.Connection[Any]:
        polaczenie = psycopg.connect(self.dsn, row_factory=dict_row)
        register_vector(polaczenie)
        return polaczenie

    # sprawdzamy czy wszystkie tabele istnieja i w razie potrzeby dodajemy startowe rekordy
    def ensure_schema_and_seed(self) -> None:
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        username VARCHAR(64) UNIQUE NOT NULL,
                        email VARCHAR(128) UNIQUE NOT NULL,
                        full_name VARCHAR(120) NOT NULL,
                        role VARCHAR(32) NOT NULL CHECK (role IN ('employee', 'hr', 'admin')),
                        department VARCHAR(64) NOT NULL,
                        password_hash VARCHAR(128) NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(128) NOT NULL DEFAULT '';")
                # aktualizujemy ograniczenie CHECK w istniejacej tabeli tak, aby dopuszczalo osobna role 'hr'
                cur.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;")
                cur.execute(
                    "ALTER TABLE users ADD CONSTRAINT users_role_check CHECK (role IN ('employee', 'hr', 'admin'));"
                )

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS documents (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        title VARCHAR(255) NOT NULL,
                        filename VARCHAR(255) NOT NULL,
                        author VARCHAR(120) DEFAULT 'System',
                        source_path VARCHAR(512) NOT NULL,
                        content_type VARCHAR(64) NOT NULL,
                        raw_content TEXT NOT NULL DEFAULT '',
                        status VARCHAR(32) NOT NULL DEFAULT 'indexed',
                        chunk_count INTEGER NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS raw_content TEXT NOT NULL DEFAULT '';")

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS document_chunks (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                        chunk_index INTEGER NOT NULL,
                        content TEXT NOT NULL,
                        embedding vector(384) NOT NULL,
                        metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute("DROP INDEX IF EXISTS idx_document_chunks_embedding;")
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding_hnsw
                        ON document_chunks USING hnsw (embedding vector_cosine_ops);
                    """
                )

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_sessions (
                        session_id VARCHAR(128) PRIMARY KEY,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        last_active_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS chat_messages (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        session_id VARCHAR(128) NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
                        role VARCHAR(16) NOT NULL CHECK (role IN ('user', 'assistant')),
                        content TEXT NOT NULL,
                        sources JSONB NOT NULL DEFAULT '[]'::jsonb,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS query_logs (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        session_id VARCHAR(128) NOT NULL,
                        query TEXT NOT NULL,
                        matched_chunks INTEGER NOT NULL DEFAULT 0,
                        top_similarity DOUBLE PRECISION,
                        used_fallback BOOLEAN NOT NULL DEFAULT FALSE,
                        latency_ms INTEGER NOT NULL DEFAULT 0,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS support_tickets (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        session_id VARCHAR(128),
                        title VARCHAR(255) NOT NULL,
                        description TEXT NOT NULL,
                        target_team VARCHAR(64) NOT NULL DEFAULT 'IT Helpdesk',
                        priority VARCHAR(32) NOT NULL DEFAULT 'medium',
                        status VARCHAR(32) NOT NULL DEFAULT 'open',
                        created_by VARCHAR(120) NOT NULL DEFAULT 'pracownik',
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute(
                    "ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS created_by VARCHAR(120) NOT NULL DEFAULT 'pracownik';"
                )
                cur.execute(
                    "ALTER TABLE support_tickets ADD COLUMN IF NOT EXISTS priority VARCHAR(32) NOT NULL DEFAULT 'medium';"
                )

                # dodajemy domyslnych uzytkownikow jesli jeszcze nie ma ich loginu ani emaila w tabeli
                uzytkownicy_startowi = [
                    ("pracownik", "anna.nowak@officepulse.local", "Anna Nowak", "employee", "Engineering", hash_password("demo123")),
                    ("admin", "krystian@officepulse.local", "Krystian Wychowaniec", "admin", "IT / DevOps", hash_password("admin123")),
                    ("hr", "marta.wisniewska@officepulse.local", "Marta Wiśniewska", "hr", "HR / People Ops", hash_password("hr123")),
                ]
                for login, email, imie, rola, dzial, skrot_hasla in uzytkownicy_startowi:
                    cur.execute(
                        "SELECT COUNT(*) AS cnt FROM users WHERE LOWER(username) = LOWER(%s) OR LOWER(email) = LOWER(%s);",
                        (login, email),
                    )
                    wiersz_u = cur.fetchone()
                    ile_u = wiersz_u["cnt"] if wiersz_u else 0
                    if ile_u == 0:
                        cur.execute(
                            """
                            INSERT INTO users (username, email, full_name, role, department, password_hash)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            ON CONFLICT DO NOTHING;
                            """,
                            (login, email.lower(), imie, rola, dzial, skrot_hasla),
                        )

                # jesli w starej bazie konto startowe 'hr' mialo przypisana role 'admin', zmieniamy ja na 'hr'
                cur.execute("UPDATE users SET role = 'hr' WHERE LOWER(username) = 'hr' AND role = 'admin';")

                # dodajemy startowe zgloszenia jesli tabela jest pusta
                cur.execute("SELECT COUNT(*) AS cnt FROM support_tickets;")
                wiersz_t = cur.fetchone()
                liczba_zgloszen = wiersz_t["cnt"] if wiersz_t else 0

                if liczba_zgloszen == 0:
                    zgloszenia_startowe = [
                        (
                            "seed-sess-1",
                            "Brak dostępu do nowego repozytorium GitLab dla projektu Phoenix",
                            "Nowy pracownik nie ma uprawnień do grupy gitlab.internal/phoenix.",
                            "IT Helpdesk / SysAdmin",
                            "high",
                            "open",
                            "pracownik",
                        ),
                        (
                            "seed-sess-2",
                            "Prośba o dokumentację konfiguracji VPN na Linux (Ubuntu 24.04)",
                            "W bazie wiedzy jest instrukcja dla Windows/macOS, brakuje sekcji dla Ubuntu.",
                            "Zespół DevOps / Platform",
                            "medium",
                            "in_progress",
                            "pracownik",
                        ),
                        (
                            "seed-sess-3",
                            "Aktualizacja procedury wniosków urlopowych w systemie HR",
                            "Pytanie o liczbę dni pracy zdalnej w Q1 — brak aktualnego dokumentu w bazie.",
                            "Dział HR / People Ops",
                            "low",
                            "open",
                            "pracownik",
                        ),
                    ]
                    for sesja, tytul, opis, zespol, priorytet, status, autor in zgloszenia_startowe:
                        cur.execute(
                            """
                            INSERT INTO support_tickets (session_id, title, description, target_team, priority, status, created_by)
                            VALUES (%s, %s, %s, %s, %s, %s, %s);
                            """,
                            (sesja, tytul, opis, zespol, priorytet, status, autor),
                        )

                # dodajemy przykladowe logi jesli tabela jest pusta
                cur.execute("SELECT COUNT(*) AS cnt FROM query_logs;")
                wiersz_l = cur.fetchone()
                liczba_logow = wiersz_l["cnt"] if wiersz_l else 0

                if liczba_logow == 0:
                    cur.execute(
                        """
                        INSERT INTO query_logs (session_id, query, matched_chunks, top_similarity, used_fallback, latency_ms)
                        VALUES
                            ('seed-sess-1', 'Jak skonfigurować dostęp do wewnętrznego klastra Kubernetes?', 3, 0.78, FALSE, 142),
                            ('seed-sess-2', 'Jaka jest procedura konfiguracji VPN na Ubuntu 24.04?', 0, 0.14, TRUE, 88);
                        """
                    )
            conn.commit()

        # probujemy zalozyc indeks unikalnosci na email bez wzgledu na wielkosc liter
        try:
            with psycopg.connect(self.dsn) as conn_idx:
                with conn_idx.cursor() as cur_idx:
                    cur_idx.execute(
                        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_lower ON users (LOWER(email)) WHERE email <> '';"
                    )
                conn_idx.commit()
        except Exception:
            pass

    def check_health(self) -> tuple[str, str]:
        try:
            with self._polacz() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) AS cnt FROM documents;")
                    wiersz = cur.fetchone()
                    ile = wiersz["cnt"] if wiersz else 0
                    return "ok", f"PostgreSQL + pgvector ({ile} dokumentów)"
        except Exception as exc:
            return "error", f"Błąd połączenia z bazą: {exc}"

    # operacje na uzytkownikach w bazie SQL
    def get_user_with_hash(self, username: str) -> Optional[tuple[UserInfo, str]]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, username, email, full_name, role, department, password_hash, created_at
                    FROM users
                    WHERE LOWER(username) = LOWER(%s);
                    """,
                    (username,),
                )
                wiersz = cur.fetchone()
        if wiersz is None:
            return None
        haslo_hash = wiersz.pop("password_hash")
        return UserInfo(**wiersz), haslo_hash

    def get_user_by_id(self, user_id: str) -> Optional[UserInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, username, email, full_name, role, department, created_at
                    FROM users
                    WHERE id = %s::uuid;
                    """,
                    (user_id,),
                )
                wiersz = cur.fetchone()
        if wiersz is None:
            return None
        return UserInfo(**wiersz)

    def list_users(self) -> list[UserInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, username, email, full_name, role, department, created_at
                    FROM users
                    ORDER BY created_at ASC;
                    """
                )
                wiersze = cur.fetchall()
        wynik = []
        for w in wiersze:
            wynik.append(UserInfo(**w))
        return wynik

    def create_user(
        self, username: str, email: str, full_name: str, role: str, department: str, password_hash: str
    ) -> UserInfo:
        czysty_login = username.strip()
        czysty_email = email.strip().lower()
        czyste_imie = full_name.strip()
        czysty_dzial = department.strip()

        try:
            with self._polacz() as conn:
                with conn.cursor() as cur:
                    # sprawdzamy czy uzytkownik o takim loginie juz istnieje
                    cur.execute(
                        "SELECT id FROM users WHERE LOWER(username) = LOWER(%s);",
                        (czysty_login,),
                    )
                    if cur.fetchone() is not None:
                        raise ValueError("Użytkownik o podanym loginie już istnieje.")

                    # sprawdzamy czy podany adres email nie jest juz uzywany przez inne konto
                    if czysty_email != "":
                        cur.execute(
                            "SELECT id FROM users WHERE LOWER(email) = LOWER(%s);",
                            (czysty_email,),
                        )
                        if cur.fetchone() is not None:
                            raise ValueError("Użytkownik o podanym adresie e-mail już istnieje.")

                    cur.execute(
                        """
                        INSERT INTO users (username, email, full_name, role, department, password_hash)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id::text, username, email, full_name, role, department, created_at;
                        """,
                        (czysty_login, czysty_email, czyste_imie, role, czysty_dzial, password_hash),
                    )
                    wiersz = cur.fetchone()
                conn.commit()
            return UserInfo(**wiersz)
        except psycopg.errors.UniqueViolation as exc:
            tekst_bledu = str(exc).lower()
            if "email" in tekst_bledu:
                raise ValueError("Użytkownik o podanym adresie e-mail już istnieje.") from exc
            raise ValueError("Użytkownik o podanym loginie już istnieje.") from exc

    def update_user(
        self,
        user_id: str,
        email: Optional[str] = None,
        full_name: Optional[str] = None,
        role: Optional[str] = None,
        department: Optional[str] = None,
        password_hash: Optional[str] = None,
    ) -> Optional[UserInfo]:
        # najpierw pobieramy obecne dane uzytkownika a potem podmieniamy tylko przeslane pola
        try:
            with self._polacz() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT email, full_name, role, department, password_hash FROM users WHERE id = %s::uuid;",
                        (user_id,),
                    )
                    obecny = cur.fetchone()
                    if obecny is None:
                        return None

                    if email is not None:
                        nowy_email = email.strip().lower()
                        # sprawdzamy czy inny uzytkownik (o innym id) nie ma juz takiego emaila
                        if nowy_email != "":
                            cur.execute(
                                "SELECT id FROM users WHERE LOWER(email) = LOWER(%s) AND id <> %s::uuid;",
                                (nowy_email, user_id),
                            )
                            if cur.fetchone() is not None:
                                raise ValueError("Użytkownik o podanym adresie e-mail już istnieje.")
                    else:
                        nowy_email = obecny["email"]

                    nowe_imie = full_name.strip() if full_name is not None else obecny["full_name"]
                    nowa_rola = role if role is not None else obecny["role"]
                    nowy_dzial = department.strip() if department is not None else obecny["department"]
                    nowe_haslo = password_hash if password_hash is not None else obecny["password_hash"]

                    cur.execute(
                        """
                        UPDATE users
                        SET email = %s, full_name = %s, role = %s, department = %s, password_hash = %s
                        WHERE id = %s::uuid
                        RETURNING id::text, username, email, full_name, role, department, created_at;
                        """,
                        (nowy_email, nowe_imie, nowa_rola, nowy_dzial, nowe_haslo, user_id),
                    )
                    wiersz = cur.fetchone()
                conn.commit()
            return UserInfo(**wiersz)
        except psycopg.errors.UniqueViolation as exc:
            raise ValueError("Użytkownik o podanym adresie e-mail już istnieje.") from exc

    def delete_user(self, user_id: str) -> bool:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM users WHERE id = %s::uuid RETURNING id;", (user_id,))
                usunieto = cur.fetchone() is not None
            conn.commit()
        return usunieto

    # operacje CRUD na dokumentach i wektorach w pgvector
    def create_document(
        self,
        title: str,
        filename: str,
        author: str,
        source_path: str,
        content_type: str,
        raw_content: str,
        chunks_with_embeddings: list[tuple[str, list[float]]],
    ) -> DocumentInfo:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO documents (title, filename, author, source_path, content_type, raw_content, status, chunk_count)
                    VALUES (%s, %s, %s, %s, %s, %s, 'indexed', %s)
                    RETURNING id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at;
                    """,
                    (title, filename, author, source_path, content_type, raw_content, len(chunks_with_embeddings)),
                )
                dok_wiersz = cur.fetchone()
                doc_id = dok_wiersz["id"]

                indeks = 0
                for tresc, wektor in chunks_with_embeddings:
                    metadane = json.dumps({"title": title, "author": author, "source_path": source_path})
                    cur.execute(
                        """
                        INSERT INTO document_chunks (document_id, chunk_index, content, embedding, metadata)
                        VALUES (%s::uuid, %s, %s, %s::vector, %s::jsonb);
                        """,
                        (doc_id, indeks, tresc, wektor, metadane),
                    )
                    indeks += 1
            conn.commit()
        return DocumentInfo(**dok_wiersz)

    def list_documents(self) -> list[DocumentInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at
                    FROM documents
                    ORDER BY updated_at DESC;
                    """
                )
                wiersze = cur.fetchall()
        wynik = []
        for w in wiersze:
            wynik.append(DocumentInfo(**w))
        return wynik

    def get_document(self, doc_id: str) -> Optional[DocumentDetail]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, title, filename, author, source_path, content_type, raw_content, status, chunk_count, created_at, updated_at
                    FROM documents
                    WHERE id = %s::uuid;
                    """,
                    (doc_id,),
                )
                dok_wiersz = cur.fetchone()
                if dok_wiersz is None:
                    return None

                cur.execute(
                    """
                    SELECT id::text, chunk_index, content
                    FROM document_chunks
                    WHERE document_id = %s::uuid
                    ORDER BY chunk_index ASC;
                    """,
                    (doc_id,),
                )
                wiersze_chunkow = cur.fetchall()

        pelny_tekst = dok_wiersz.pop("raw_content")
        if not pelny_tekst:
            czesci = []
            for c in wiersze_chunkow:
                czesci.append(c["content"])
            pelny_tekst = "\n\n".join(czesci)

        lista_chunkow = []
        for c in wiersze_chunkow:
            lista_chunkow.append(DocumentChunkInfo(**c))

        return DocumentDetail(**dok_wiersz, raw_content=pelny_tekst, chunks=lista_chunkow)

    def update_document(
        self,
        doc_id: str,
        title: Optional[str],
        author: Optional[str],
        raw_content: Optional[str],
        chunks_with_embeddings: Optional[list[tuple[str, list[float]]]],
    ) -> Optional[DocumentInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT title, author, source_path FROM documents WHERE id = %s::uuid;", (doc_id,))
                istniejacy = cur.fetchone()
                if istniejacy is None:
                    return None

                nowy_tytul = title if title is not None else istniejacy["title"]
                nowy_autor = author if author is not None else istniejacy["author"]
                sciezka = istniejacy["source_path"]

                if raw_content is not None and chunks_with_embeddings is not None:
                    cur.execute(
                        """
                        UPDATE documents
                        SET title = %s, author = %s, raw_content = %s, chunk_count = %s, updated_at = NOW()
                        WHERE id = %s::uuid
                        RETURNING id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at;
                        """,
                        (nowy_tytul, nowy_autor, raw_content, len(chunks_with_embeddings), doc_id),
                    )
                    dok_wiersz = cur.fetchone()

                    # podmieniamy stare wektory na nowe po zmianie tresci dokumentu
                    cur.execute("DELETE FROM document_chunks WHERE document_id = %s::uuid;", (doc_id,))
                    indeks = 0
                    for tresc, wektor in chunks_with_embeddings:
                        metadane = json.dumps({"title": nowy_tytul, "author": nowy_autor, "source_path": sciezka})
                        cur.execute(
                            """
                            INSERT INTO document_chunks (document_id, chunk_index, content, embedding, metadata)
                            VALUES (%s::uuid, %s, %s, %s::vector, %s::jsonb);
                            """,
                            (doc_id, indeks, tresc, wektor, metadane),
                        )
                        indeks += 1
                else:
                    cur.execute(
                        """
                        UPDATE documents
                        SET title = %s, author = %s, updated_at = NOW()
                        WHERE id = %s::uuid
                        RETURNING id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at;
                        """,
                        (nowy_tytul, nowy_autor, doc_id),
                    )
                    dok_wiersz = cur.fetchone()
            conn.commit()
        return DocumentInfo(**dok_wiersz)

    def delete_document(self, doc_id: str) -> bool:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM documents WHERE id = %s::uuid RETURNING id;", (doc_id,))
                usunieto = cur.fetchone() is not None
            conn.commit()
        return usunieto

    # wyszukiwanie najblizszych wektorow operatorem odleglosci cosinusowej <=>
    def search_chunks(self, query_embedding: list[float], top_k: int) -> list[SourceChunk]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        c.id::text AS chunk_id,
                        c.document_id::text AS document_id,
                        d.title AS document_title,
                        d.source_path,
                        d.author,
                        c.content,
                        1 - (c.embedding <=> %s::vector) AS similarity
                    FROM document_chunks c
                    JOIN documents d ON d.id = c.document_id
                    ORDER BY c.embedding <=> %s::vector
                    LIMIT %s;
                    """,
                    (query_embedding, query_embedding, top_k),
                )
                wiersze = cur.fetchall()

        wyniki = []
        for w in wiersze:
            wyniki.append(
                SourceChunk(
                    chunk_id=w["chunk_id"],
                    document_id=w["document_id"],
                    document_title=w["document_title"],
                    source_path=w["source_path"],
                    author=w["author"],
                    similarity=round(float(w["similarity"]), 4),
                    content=w["content"],
                )
            )
        return wyniki

    # historia rozmow czatu
    def ensure_session(self, session_id: str) -> None:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_sessions (session_id)
                    VALUES (%s)
                    ON CONFLICT (session_id) DO UPDATE SET last_active_at = NOW();
                    """,
                    (session_id,),
                )
            conn.commit()

    def add_message(self, session_id: str, role: str, content: str, sources: list[dict[str, Any]]) -> None:
        self.ensure_session(session_id)
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO chat_messages (session_id, role, content, sources)
                    VALUES (%s, %s, %s, %s::jsonb);
                    """,
                    (session_id, role, content, json.dumps(sources)),
                )
            conn.commit()

    def get_session_messages(self, session_id: str) -> list[ChatMessageInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, role, content, sources, created_at
                    FROM chat_messages
                    WHERE session_id = %s
                    ORDER BY created_at ASC;
                    """,
                    (session_id,),
                )
                wiersze = cur.fetchall()
        wynik = []
        for w in wiersze:
            wynik.append(ChatMessageInfo(**w))
        return wynik

    # logi zapytan
    def log_query(
        self,
        session_id: str,
        query: str,
        matched_chunks: int,
        top_similarity: Optional[float],
        used_fallback: bool,
        latency_ms: int,
    ) -> None:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO query_logs (session_id, query, matched_chunks, top_similarity, used_fallback, latency_ms)
                    VALUES (%s, %s, %s, %s, %s, %s);
                    """,
                    (session_id, query, matched_chunks, top_similarity, used_fallback, latency_ms),
                )
            conn.commit()

    def list_query_logs(self, limit: int = 50) -> list[QueryLogInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, session_id, query, matched_chunks, top_similarity, used_fallback, latency_ms, created_at
                    FROM query_logs
                    ORDER BY created_at DESC
                    LIMIT %s;
                    """,
                    (limit,),
                )
                wiersze = cur.fetchall()
        wynik = []
        for w in wiersze:
            wynik.append(QueryLogInfo(**w))
        return wynik

    def delete_query_log(self, log_id: str) -> bool:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM query_logs WHERE id = %s::uuid RETURNING id;", (log_id,))
                usunieto = cur.fetchone() is not None
            conn.commit()
        return usunieto

    def clear_query_logs(self) -> int:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM query_logs;")
                ile = cur.rowcount or 0
            conn.commit()
        return ile

    # zgloszenia wsparcia (tickety)
    def create_ticket(
        self,
        session_id: Optional[str],
        title: str,
        description: str,
        target_team: str,
        priority: str = "medium",
        created_by: str = "pracownik",
    ) -> TicketInfo:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO support_tickets (session_id, title, description, target_team, priority, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id::text, session_id, title, description, target_team, priority, status, created_by, created_at;
                    """,
                    (session_id, title, description, target_team, priority, created_by),
                )
                wiersz = cur.fetchone()
            conn.commit()
        return TicketInfo(**wiersz)

    def list_tickets(self) -> list[TicketInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, session_id, title, description, target_team, priority, status, created_by, created_at
                    FROM support_tickets
                    ORDER BY created_at DESC;
                    """
                )
                wiersze = cur.fetchall()
        wynik = []
        for w in wiersze:
            wynik.append(TicketInfo(**w))
        return wynik

    def get_ticket(self, ticket_id: str) -> Optional[TicketInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, session_id, title, description, target_team, priority, status, created_by, created_at
                    FROM support_tickets
                    WHERE id = %s::uuid;
                    """,
                    (ticket_id,),
                )
                wiersz = cur.fetchone()
        if wiersz is None:
            return None
        return TicketInfo(**wiersz)

    def update_ticket(
        self,
        ticket_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        target_team: Optional[str] = None,
        priority: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Optional[TicketInfo]:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT title, description, target_team, priority, status FROM support_tickets WHERE id = %s::uuid;",
                    (ticket_id,),
                )
                obecne = cur.fetchone()
                if obecne is None:
                    return None

                nowy_tytul = title if title is not None else obecne["title"]
                nowy_opis = description if description is not None else obecne["description"]
                nowy_zespol = target_team if target_team is not None else obecne["target_team"]
                nowy_priorytet = priority if priority is not None else obecne["priority"]
                nowy_status = status if status is not None else obecne["status"]

                cur.execute(
                    """
                    UPDATE support_tickets
                    SET title = %s, description = %s, target_team = %s, priority = %s, status = %s
                    WHERE id = %s::uuid
                    RETURNING id::text, session_id, title, description, target_team, priority, status, created_by, created_at;
                    """,
                    (nowy_tytul, nowy_opis, nowy_zespol, nowy_priorytet, nowy_status, ticket_id),
                )
                wiersz = cur.fetchone()
            conn.commit()
        return TicketInfo(**wiersz)

    def delete_ticket(self, ticket_id: str) -> bool:
        with self._polacz() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM support_tickets WHERE id = %s::uuid RETURNING id;", (ticket_id,))
                usunieto = cur.fetchone() is not None
            conn.commit()
        return usunieto
