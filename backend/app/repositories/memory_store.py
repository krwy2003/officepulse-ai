from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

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
