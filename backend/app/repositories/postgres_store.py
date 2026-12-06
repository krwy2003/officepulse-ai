from __future__ import annotations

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


class PostgresStore:
    """PostgreSQL + pgvector store with automatic schema migration and full CRUD."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _connect(self) -> psycopg.Connection[Any]:
        conn = psycopg.connect(self.dsn, row_factory=dict_row)
        register_vector(conn)
        return conn

    def ensure_schema_and_seed(self) -> None:
        """Auto-migrate tables/columns and seed demo users & tickets on existing volumes."""
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        username VARCHAR(64) UNIQUE NOT NULL,
                        email VARCHAR(128) NOT NULL DEFAULT '',
                        full_name VARCHAR(120) NOT NULL,
                        role VARCHAR(32) NOT NULL CHECK (role IN ('employee', 'admin')),
                        department VARCHAR(64) NOT NULL,
                        password_hash VARCHAR(128) NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )
                cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS email VARCHAR(128) NOT NULL DEFAULT '';")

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

                seed_users = [
                    (
                        "pracownik",
                        "anna.nowak@officepulse.local",
                        "Anna Nowak (Inżynier)",
                        "employee",
                        "Engineering",
                        hash_password("demo123"),
                    ),
                    (
                        "admin",
                        "krystian@officepulse.local",
                        "Krystian Wychowaniec (Admin IT)",
                        "admin",
                        "IT / DevOps",
                        hash_password("admin123"),
                    ),
                    (
                        "hr",
                        "marta.wisniewska@officepulse.local",
                        "Marta Wiśniewska (HR Manager)",
                        "admin",
                        "HR / People Ops",
                        hash_password("hr123"),
                    ),
                ]
                for uname, email, fname, role, dept, phash in seed_users:
                    cur.execute(
                        """
                        INSERT INTO users (username, email, full_name, role, department, password_hash)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (username) DO NOTHING;
                        """,
                        (uname, email, fname, role, dept, phash),
                    )

                cur.execute("SELECT COUNT(*) AS cnt FROM support_tickets;")
                t_cnt = (cur.fetchone() or {}).get("cnt", 0)
                if t_cnt == 0:
                    seed_tickets = [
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
                    for sid, title, desc, team, prio, st, cby in seed_tickets:
                        cur.execute(
                            """
                            INSERT INTO support_tickets (session_id, title, description, target_team, priority, status, created_by)
                            VALUES (%s, %s, %s, %s, %s, %s, %s);
                            """,
                            (sid, title, desc, team, prio, st, cby),
                        )

                cur.execute("SELECT COUNT(*) AS cnt FROM query_logs;")
                l_cnt = (cur.fetchone() or {}).get("cnt", 0)
                if l_cnt == 0:
                    cur.execute(
                        """
                        INSERT INTO query_logs (session_id, query, matched_chunks, top_similarity, used_fallback, latency_ms)
                        VALUES
                            ('seed-sess-1', 'Jak skonfigurować dostęp do wewnętrznego klastra Kubernetes?', 3, 0.78, FALSE, 142),
                            ('seed-sess-2', 'Jaka jest procedura konfiguracji VPN na Ubuntu 24.04?', 0, 0.14, TRUE, 88);
                        """
                    )
            conn.commit()

    def check_health(self) -> tuple[str, str]:
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) AS cnt FROM documents;")
                    row = cur.fetchone()
                    cnt = row["cnt"] if row else 0
                    return "ok", f"PostgreSQL + pgvector ({cnt} dokumentów)"
        except Exception as exc:
            return "error", f"Błąd połączenia z bazą: {exc}"

    # --- Users CRUD ---

    def get_user_with_hash(self, username: str) -> Optional[tuple[UserInfo, str]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, username, email, full_name, role, department, password_hash, created_at
                    FROM users
                    WHERE LOWER(username) = LOWER(%s);
                    """,
                    (username,),
                )
                row = cur.fetchone()
        if not row:
            return None
        phash = row.pop("password_hash")
        return UserInfo(**row), phash

    def get_user_by_id(self, user_id: str) -> Optional[UserInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, username, email, full_name, role, department, created_at
                    FROM users
                    WHERE id = %s::uuid;
                    """,
                    (user_id,),
                )
                row = cur.fetchone()
        return UserInfo(**row) if row else None

    def list_users(self) -> list[UserInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, username, email, full_name, role, department, created_at
                    FROM users
                    ORDER BY created_at ASC;
                    """
                )
                rows = cur.fetchall()
        return [UserInfo(**r) for r in rows]

    def create_user(
        self, username: str, email: str, full_name: str, role: str, department: str, password_hash: str
    ) -> UserInfo:
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO users (username, email, full_name, role, department, password_hash)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id::text, username, email, full_name, role, department, created_at;
                        """,
                        (username, email, full_name, role, department, password_hash),
                    )
                    row = cur.fetchone()
                conn.commit()
            return UserInfo(**row)
        except psycopg.errors.UniqueViolation as exc:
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
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE users
                    SET
                        email = COALESCE(%s, email),
                        full_name = COALESCE(%s, full_name),
                        role = COALESCE(%s, role),
                        department = COALESCE(%s, department),
                        password_hash = COALESCE(%s, password_hash)
                    WHERE id = %s::uuid
                    RETURNING id::text, username, email, full_name, role, department, created_at;
                    """,
                    (email, full_name, role, department, password_hash, user_id),
                )
                row = cur.fetchone()
            conn.commit()
        return UserInfo(**row) if row else None

    def delete_user(self, user_id: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM users WHERE id = %s::uuid RETURNING id;", (user_id,))
                deleted = cur.fetchone() is not None
            conn.commit()
        return deleted

    # --- Documents CRUD ---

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
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO documents (title, filename, author, source_path, content_type, raw_content, status, chunk_count)
                    VALUES (%s, %s, %s, %s, %s, %s, 'indexed', %s)
                    RETURNING id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at;
                    """,
                    (title, filename, author, source_path, content_type, raw_content, len(chunks_with_embeddings)),
                )
                doc_row = cur.fetchone()
                doc_id = doc_row["id"]

                for idx, (content, embedding) in enumerate(chunks_with_embeddings):
                    cur.execute(
                        """
                        INSERT INTO document_chunks (document_id, chunk_index, content, embedding, metadata)
                        VALUES (%s::uuid, %s, %s, %s::vector, %s::jsonb);
                        """,
                        (
                            doc_id,
                            idx,
                            content,
                            embedding,
                            json.dumps({"title": title, "author": author, "source_path": source_path}),
                        ),
                    )
            conn.commit()
        return DocumentInfo(**doc_row)

    def list_documents(self) -> list[DocumentInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at
                    FROM documents
                    ORDER BY updated_at DESC;
                    """
                )
                rows = cur.fetchall()
        return [DocumentInfo(**r) for r in rows]

    def get_document(self, doc_id: str) -> Optional[DocumentDetail]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, title, filename, author, source_path, content_type, raw_content, status, chunk_count, created_at, updated_at
                    FROM documents
                    WHERE id = %s::uuid;
                    """,
                    (doc_id,),
                )
                doc_row = cur.fetchone()
                if not doc_row:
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
                chunk_rows = cur.fetchall()
        raw_text = doc_row.pop("raw_content") or "\n\n".join(c["content"] for c in chunk_rows)
        return DocumentDetail(
            **doc_row,
            raw_content=raw_text,
            chunks=[DocumentChunkInfo(**c) for c in chunk_rows],
        )

    def update_document(
        self,
        doc_id: str,
        title: Optional[str],
        author: Optional[str],
        raw_content: Optional[str],
        chunks_with_embeddings: Optional[list[tuple[str, list[float]]]],
    ) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT title, author, source_path FROM documents WHERE id = %s::uuid;", (doc_id,))
                existing = cur.fetchone()
                if not existing:
                    return None
                final_title = title if title is not None else existing["title"]
                final_author = author if author is not None else existing["author"]
                source_path = existing["source_path"]

                if raw_content is not None and chunks_with_embeddings is not None:
                    cur.execute(
                        """
                        UPDATE documents
                        SET title = %s, author = %s, raw_content = %s, chunk_count = %s, updated_at = NOW()
                        WHERE id = %s::uuid
                        RETURNING id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at;
                        """,
                        (final_title, final_author, raw_content, len(chunks_with_embeddings), doc_id),
                    )
                    doc_row = cur.fetchone()
                    cur.execute("DELETE FROM document_chunks WHERE document_id = %s::uuid;", (doc_id,))
                    for idx, (content, embedding) in enumerate(chunks_with_embeddings):
                        cur.execute(
                            """
                            INSERT INTO document_chunks (document_id, chunk_index, content, embedding, metadata)
                            VALUES (%s::uuid, %s, %s, %s::vector, %s::jsonb);
                            """,
                            (
                                doc_id,
                                idx,
                                content,
                                embedding,
                                json.dumps({"title": final_title, "author": final_author, "source_path": source_path}),
                            ),
                        )
                else:
                    cur.execute(
                        """
                        UPDATE documents
                        SET title = %s, author = %s, updated_at = NOW()
                        WHERE id = %s::uuid
                        RETURNING id::text, title, filename, author, source_path, content_type, status, chunk_count, created_at, updated_at;
                        """,
                        (final_title, final_author, doc_id),
                    )
                    doc_row = cur.fetchone()
            conn.commit()
        return DocumentInfo(**doc_row)

    def delete_document(self, doc_id: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM documents WHERE id = %s::uuid RETURNING id;", (doc_id,))
                deleted = cur.fetchone() is not None
            conn.commit()
        return deleted

    def search_chunks(self, query_embedding: list[float], top_k: int) -> list[SourceChunk]:
        with self._connect() as conn:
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
                rows = cur.fetchall()
        return [
            SourceChunk(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                document_title=r["document_title"],
                source_path=r["source_path"],
                author=r["author"],
                similarity=round(float(r["similarity"]), 4),
                content=r["content"],
            )
            for r in rows
        ]

    # --- Chat & Sessions ---

    def ensure_session(self, session_id: str) -> None:
        with self._connect() as conn:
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
        with self._connect() as conn:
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
        with self._connect() as conn:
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
                rows = cur.fetchall()
        return [ChatMessageInfo(**r) for r in rows]

    # --- Logs CRUD ---

    def log_query(
        self,
        session_id: str,
        query: str,
        matched_chunks: int,
        top_similarity: Optional[float],
        used_fallback: bool,
        latency_ms: int,
    ) -> None:
        with self._connect() as conn:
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
        with self._connect() as conn:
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
                rows = cur.fetchall()
        return [QueryLogInfo(**r) for r in rows]

    def delete_query_log(self, log_id: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM query_logs WHERE id = %s::uuid RETURNING id;", (log_id,))
                deleted = cur.fetchone() is not None
            conn.commit()
        return deleted

    def clear_query_logs(self) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM query_logs;")
                cnt = cur.rowcount or 0
            conn.commit()
        return cnt

    # --- Tickets CRUD ---

    def create_ticket(
        self,
        session_id: Optional[str],
        title: str,
        description: str,
        target_team: str,
        priority: str = "medium",
        created_by: str = "pracownik",
    ) -> TicketInfo:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO support_tickets (session_id, title, description, target_team, priority, created_by)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id::text, session_id, title, description, target_team, priority, status, created_by, created_at;
                    """,
                    (session_id, title, description, target_team, priority, created_by),
                )
                row = cur.fetchone()
            conn.commit()
        return TicketInfo(**row)

    def list_tickets(self) -> list[TicketInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, session_id, title, description, target_team, priority, status, created_by, created_at
                    FROM support_tickets
                    ORDER BY created_at DESC;
                    """
                )
                rows = cur.fetchall()
        return [TicketInfo(**r) for r in rows]

    def get_ticket(self, ticket_id: str) -> Optional[TicketInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id::text, session_id, title, description, target_team, priority, status, created_by, created_at
                    FROM support_tickets
                    WHERE id = %s::uuid;
                    """,
                    (ticket_id,),
                )
                row = cur.fetchone()
        return TicketInfo(**row) if row else None

    def update_ticket(
        self,
        ticket_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        target_team: Optional[str] = None,
        priority: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Optional[TicketInfo]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE support_tickets
                    SET
                        title = COALESCE(%s, title),
                        description = COALESCE(%s, description),
                        target_team = COALESCE(%s, target_team),
                        priority = COALESCE(%s, priority),
                        status = COALESCE(%s, status)
                    WHERE id = %s::uuid
                    RETURNING id::text, session_id, title, description, target_team, priority, status, created_by, created_at;
                    """,
                    (title, description, target_team, priority, status, ticket_id),
                )
                row = cur.fetchone()
            conn.commit()
        return TicketInfo(**row) if row else None

    def delete_ticket(self, ticket_id: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM support_tickets WHERE id = %s::uuid RETURNING id;", (ticket_id,))
                deleted = cur.fetchone() is not None
            conn.commit()
        return deleted
