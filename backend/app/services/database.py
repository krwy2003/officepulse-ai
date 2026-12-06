from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.config import settings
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


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class InMemoryStore:
    """In-memory vector & relational store with full CRUD for unit tests and local zero-DB runs."""

    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        self.documents: dict[str, dict[str, Any]] = {}
        self.chunks: list[dict[str, Any]] = []
        self.sessions: dict[str, dict[str, Any]] = {}
        self.messages: list[dict[str, Any]] = []

        u1_id = str(uuid.uuid4())
        u2_id = str(uuid.uuid4())
        u3_id = str(uuid.uuid4())
        self.users: dict[str, dict[str, Any]] = {
            u1_id: {
                "id": u1_id,
                "username": "pracownik",
                "email": "anna.nowak@officepulse.local",
                "full_name": "Anna Nowak (Inżynier)",
                "role": "employee",
                "department": "Engineering",
                "password_hash": hash_password("demo123"),
                "created_at": now,
            },
            u2_id: {
                "id": u2_id,
                "username": "admin",
                "email": "krystian@officepulse.local",
                "full_name": "Krystian Wychowaniec (Admin IT)",
                "role": "admin",
                "department": "IT / DevOps",
                "password_hash": hash_password("admin123"),
                "created_at": now,
            },
            u3_id: {
                "id": u3_id,
                "username": "hr",
                "email": "marta.wisniewska@officepulse.local",
                "full_name": "Marta Wiśniewska (HR Manager)",
                "role": "admin",
                "department": "HR / People Ops",
                "password_hash": hash_password("hr123"),
                "created_at": now,
            },
        }
        self.query_logs: list[dict[str, Any]] = [
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-1",
                "query": "Jak skonfigurować dostęp do wewnętrznego klastra Kubernetes?",
                "matched_chunks": 3,
                "top_similarity": 0.78,
                "used_fallback": False,
                "latency_ms": 142,
                "created_at": now,
            },
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-2",
                "query": "Jaka jest procedura konfiguracji VPN na Ubuntu 24.04?",
                "matched_chunks": 0,
                "top_similarity": 0.14,
                "used_fallback": True,
                "latency_ms": 88,
                "created_at": now,
            },
        ]
        self.tickets: list[dict[str, Any]] = [
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-1",
                "title": "Brak dostępu do nowego repozytorium GitLab dla projektu Phoenix",
                "description": "Nowy pracownik nie ma uprawnień do grupy gitlab.internal/phoenix.",
                "target_team": "IT Helpdesk / SysAdmin",
                "priority": "high",
                "status": "open",
                "created_by": "pracownik",
                "created_at": now,
            },
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-2",
                "title": "Prośba o dokumentację konfiguracji VPN na Linux (Ubuntu 24.04)",
                "description": "W bazie wiedzy jest instrukcja dla Windows/macOS, brakuje sekcji dla Ubuntu.",
                "target_team": "Zespół DevOps / Platform",
                "priority": "medium",
                "status": "in_progress",
                "created_by": "pracownik",
                "created_at": now,
            },
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-3",
                "title": "Aktualizacja procedury wniosków urlopowych w systemie HR",
                "description": "Pytanie o liczbę dni pracy zdalnej w Q1 — brak aktualnego dokumentu w bazie.",
                "target_team": "Dział HR / People Ops",
                "priority": "low",
                "status": "open",
                "created_by": "pracownik",
                "created_at": now,
            },
        ]

    def ensure_schema_and_seed(self) -> None:
        return

    def check_health(self) -> tuple[str, str]:
        return "ok", f"In-memory store ({len(self.documents)} dokumentów, {len(self.users)} użytkowników)"

    # --- Users CRUD ---

    def _to_user_info(self, u: dict[str, Any]) -> UserInfo:
        return UserInfo(
            id=u["id"],
            username=u["username"],
            email=u.get("email", ""),
            full_name=u["full_name"],
            role=u["role"],
            department=u["department"],
            created_at=u.get("created_at"),
        )

    def get_user_with_hash(self, username: str) -> Optional[tuple[UserInfo, str]]:
        for u in self.users.values():
            if u["username"].lower() == username.lower():
                return self._to_user_info(u), u["password_hash"]
        return None

    def get_user_by_id(self, user_id: str) -> Optional[UserInfo]:
        u = self.users.get(user_id)
        return self._to_user_info(u) if u else None

    def list_users(self) -> list[UserInfo]:
        ordered = sorted(self.users.values(), key=lambda x: x["created_at"])
        return [self._to_user_info(u) for u in ordered]

    def create_user(
        self, username: str, email: str, full_name: str, role: str, department: str, password_hash: str
    ) -> UserInfo:
        for existing in self.users.values():
            if existing["username"].lower() == username.lower():
                raise ValueError("Użytkownik o podanym loginie już istnieje.")
        uid = str(uuid.uuid4())
        user_dict = {
            "id": uid,
            "username": username,
            "email": email,
            "full_name": full_name,
            "role": role,
            "department": department,
            "password_hash": password_hash,
            "created_at": datetime.now(timezone.utc),
        }
        self.users[uid] = user_dict
        return self._to_user_info(user_dict)

    def update_user(
        self,
        user_id: str,
        email: Optional[str] = None,
        full_name: Optional[str] = None,
        role: Optional[str] = None,
        department: Optional[str] = None,
        password_hash: Optional[str] = None,
    ) -> Optional[UserInfo]:
        u = self.users.get(user_id)
        if not u:
            return None
        if email is not None:
            u["email"] = email
        if full_name is not None:
            u["full_name"] = full_name
        if role is not None:
            u["role"] = role
        if department is not None:
            u["department"] = department
        if password_hash is not None:
            u["password_hash"] = password_hash
        return self._to_user_info(u)

    def delete_user(self, user_id: str) -> bool:
        return self.users.pop(user_id, None) is not None

    # --- Documents CRUD ---

    def _to_doc_info(self, d: dict[str, Any]) -> DocumentInfo:
        return DocumentInfo(
            id=d["id"],
            title=d["title"],
            filename=d["filename"],
            author=d["author"],
            source_path=d["source_path"],
            content_type=d["content_type"],
            status=d["status"],
            chunk_count=d["chunk_count"],
            created_at=d["created_at"],
            updated_at=d["updated_at"],
        )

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
        now = datetime.now(timezone.utc)
        doc_id = str(uuid.uuid4())
        doc = {
            "id": doc_id,
            "title": title,
            "filename": filename,
            "author": author,
            "source_path": source_path,
            "content_type": content_type,
            "raw_content": raw_content,
            "status": "indexed",
            "chunk_count": len(chunks_with_embeddings),
            "created_at": now,
            "updated_at": now,
        }
        self.documents[doc_id] = doc
        for idx, (content, embedding) in enumerate(chunks_with_embeddings):
            self.chunks.append(
                {
                    "id": str(uuid.uuid4()),
                    "document_id": doc_id,
                    "chunk_index": idx,
                    "content": content,
                    "embedding": embedding,
                    "metadata": {"title": title, "author": author, "source_path": source_path},
                }
            )
        return self._to_doc_info(doc)

    def list_documents(self) -> list[DocumentInfo]:
        docs = sorted(self.documents.values(), key=lambda d: d["updated_at"], reverse=True)
        return [self._to_doc_info(d) for d in docs]

    def get_document(self, doc_id: str) -> Optional[DocumentDetail]:
        d = self.documents.get(doc_id)
        if not d:
            return None
        doc_chunks = sorted(
            [c for c in self.chunks if c["document_id"] == doc_id],
            key=lambda c: c["chunk_index"],
        )
        raw = d.get("raw_content") or "\n\n".join(c["content"] for c in doc_chunks)
        return DocumentDetail(
            **self._to_doc_info(d).model_dump(),
            raw_content=raw,
            chunks=[
                DocumentChunkInfo(id=c["id"], chunk_index=c["chunk_index"], content=c["content"])
                for c in doc_chunks
            ],
        )

    def update_document(
        self,
        doc_id: str,
        title: Optional[str],
        author: Optional[str],
        raw_content: Optional[str],
        chunks_with_embeddings: Optional[list[tuple[str, list[float]]]],
    ) -> Optional[DocumentInfo]:
        d = self.documents.get(doc_id)
        if not d:
            return None
        if title is not None:
            d["title"] = title
        if author is not None:
            d["author"] = author
        if raw_content is not None and chunks_with_embeddings is not None:
            d["raw_content"] = raw_content
            d["chunk_count"] = len(chunks_with_embeddings)
            self.chunks = [c for c in self.chunks if c["document_id"] != doc_id]
            for idx, (content, embedding) in enumerate(chunks_with_embeddings):
                self.chunks.append(
                    {
                        "id": str(uuid.uuid4()),
                        "document_id": doc_id,
                        "chunk_index": idx,
                        "content": content,
                        "embedding": embedding,
                        "metadata": {
                            "title": d["title"],
                            "author": d["author"],
                            "source_path": d["source_path"],
                        },
                    }
                )
        d["updated_at"] = datetime.now(timezone.utc)
        return self._to_doc_info(d)

    def delete_document(self, doc_id: str) -> bool:
        if doc_id not in self.documents:
            return False
        del self.documents[doc_id]
        self.chunks = [c for c in self.chunks if c["document_id"] != doc_id]
        return True

    def search_chunks(self, query_embedding: list[float], top_k: int) -> list[SourceChunk]:
        scored: list[tuple[float, dict[str, Any]]] = []
        for ch in self.chunks:
            sim = _cosine_similarity(query_embedding, ch["embedding"])
            scored.append((sim, ch))
        scored.sort(key=lambda item: item[0], reverse=True)

        results: list[SourceChunk] = []
        for sim, ch in scored[:top_k]:
            doc = self.documents.get(ch["document_id"], {})
            results.append(
                SourceChunk(
                    chunk_id=ch["id"],
                    document_id=ch["document_id"],
                    document_title=doc.get("title", "Unknown"),
                    source_path=doc.get("source_path", ""),
                    author=doc.get("author", "System"),
                    similarity=round(float(sim), 4),
                    content=ch["content"],
                )
            )
        return results

    # --- Chat & Sessions ---

    def ensure_session(self, session_id: str) -> None:
        now = datetime.now(timezone.utc)
        if session_id not in self.sessions:
            self.sessions[session_id] = {"session_id": session_id, "created_at": now, "last_active_at": now}
        else:
            self.sessions[session_id]["last_active_at"] = now

    def add_message(self, session_id: str, role: str, content: str, sources: list[dict[str, Any]]) -> None:
        self.ensure_session(session_id)
        self.messages.append(
            {
                "id": str(uuid.uuid4()),
                "session_id": session_id,
                "role": role,
                "content": content,
                "sources": sources,
                "created_at": datetime.now(timezone.utc),
            }
        )

    def get_session_messages(self, session_id: str) -> list[ChatMessageInfo]:
        msgs = [m for m in self.messages if m["session_id"] == session_id]
        return [ChatMessageInfo(**{k: m[k] for k in ("id", "role", "content", "sources", "created_at")}) for m in msgs]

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
        self.query_logs.append(
            {
                "id": str(uuid.uuid4()),
                "session_id": session_id,
                "query": query,
                "matched_chunks": matched_chunks,
                "top_similarity": top_similarity,
                "used_fallback": used_fallback,
                "latency_ms": latency_ms,
                "created_at": datetime.now(timezone.utc),
            }
        )

    def list_query_logs(self, limit: int = 50) -> list[QueryLogInfo]:
        return [QueryLogInfo(**l) for l in reversed(self.query_logs[-limit:])]

    def delete_query_log(self, log_id: str) -> bool:
        before = len(self.query_logs)
        self.query_logs = [l for l in self.query_logs if l["id"] != log_id]
        return len(self.query_logs) < before

    def clear_query_logs(self) -> int:
        cnt = len(self.query_logs)
        self.query_logs.clear()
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
        ticket = {
            "id": str(uuid.uuid4()),
            "session_id": session_id,
            "title": title,
            "description": description,
            "target_team": target_team,
            "priority": priority,
            "status": "open",
            "created_by": created_by,
            "created_at": datetime.now(timezone.utc),
        }
        self.tickets.append(ticket)
        return TicketInfo(**ticket)

    def list_tickets(self) -> list[TicketInfo]:
        return [TicketInfo(**t) for t in reversed(self.tickets)]

    def get_ticket(self, ticket_id: str) -> Optional[TicketInfo]:
        for t in self.tickets:
            if t["id"] == ticket_id:
                return TicketInfo(**t)
        return None

    def update_ticket(
        self,
        ticket_id: str,
        title: Optional[str] = None,
        description: Optional[str] = None,
        target_team: Optional[str] = None,
        priority: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Optional[TicketInfo]:
        for t in self.tickets:
            if t["id"] == ticket_id:
                if title is not None:
                    t["title"] = title
                if description is not None:
                    t["description"] = description
                if target_team is not None:
                    t["target_team"] = target_team
                if priority is not None:
                    t["priority"] = priority
                if status is not None:
                    t["status"] = status
                return TicketInfo(**t)
        return None

    def delete_ticket(self, ticket_id: str) -> bool:
        before = len(self.tickets)
        self.tickets = [t for t in self.tickets if t["id"] != ticket_id]
        return len(self.tickets) < before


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

                # Seed demo users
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

                # Seed initial tickets if table is empty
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

                # Seed initial query logs if empty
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


def create_store() -> InMemoryStore | PostgresStore:
    if settings.database_url.startswith("memory://"):
        return InMemoryStore()
    return PostgresStore(settings.database_url)
