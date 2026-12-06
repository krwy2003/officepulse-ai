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


# obliczamy podobienstwo cosinusowe dwoch wektorow ze wzoru z algebry
def _podobienstwo_cosinusowe(wektor_a: list[float], wektor_b: list[float]) -> float:
    iloczyn = 0.0
    suma_a = 0.0
    suma_b = 0.0

    for i in range(len(wektor_a)):
        iloczyn += wektor_a[i] * wektor_b[i]
        suma_a += wektor_a[i] * wektor_a[i]
        suma_b += wektor_b[i] * wektor_b[i]

    dlugosc_a = math.sqrt(suma_a)
    dlugosc_b = math.sqrt(suma_b)
    if dlugosc_a == 0 or dlugosc_b == 0:
        return 0.0

    return iloczyn / (dlugosc_a * dlugosc_b)


# prosta baza danych w pamieci RAM uzywana do testow i uruchamiania bez Dockera
class InMemoryStore:
    def __init__(self) -> None:
        teraz = datetime.now(timezone.utc)
        self.documents = {}
        self.chunks = []
        self.sessions = {}
        self.messages = []

        # dodajemy trzy startowe konta uzytkownikow na potrzeby testow i prezentacji
        id_prac = str(uuid.uuid4())
        id_adm = str(uuid.uuid4())
        id_hr = str(uuid.uuid4())

        self.users = {
            id_prac: {
                "id": id_prac,
                "username": "pracownik",
                "email": "anna.nowak@officepulse.local",
                "full_name": "Anna Nowak",
                "role": "employee",
                "department": "Engineering",
                "password_hash": hash_password("demo123"),
                "created_at": teraz,
            },
            id_adm: {
                "id": id_adm,
                "username": "admin",
                "email": "krystian@officepulse.local",
                "full_name": "Krystian Wychowaniec",
                "role": "admin",
                "department": "IT / DevOps",
                "password_hash": hash_password("admin123"),
                "created_at": teraz,
            },
            id_hr: {
                "id": id_hr,
                "username": "hr",
                "email": "marta.wisniewska@officepulse.local",
                "full_name": "Marta Wiśniewska",
                "role": "admin",
                "department": "HR / People Ops",
                "password_hash": hash_password("hr123"),
                "created_at": teraz,
            },
        }

        # przykladowe wpisy w logach zapytan
        self.query_logs = [
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-1",
                "query": "Jak skonfigurować dostęp do wewnętrznego klastra Kubernetes?",
                "matched_chunks": 3,
                "top_similarity": 0.78,
                "used_fallback": False,
                "latency_ms": 142,
                "created_at": teraz,
            },
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-2",
                "query": "Jaka jest procedura konfiguracji VPN na Ubuntu 24.04?",
                "matched_chunks": 0,
                "top_similarity": 0.14,
                "used_fallback": True,
                "latency_ms": 88,
                "created_at": teraz,
            },
        ]

        # startowe zgloszenia w systemie
        self.tickets = [
            {
                "id": str(uuid.uuid4()),
                "session_id": "seed-sess-1",
                "title": "Brak dostępu do nowego repozytorium GitLab dla projektu Phoenix",
                "description": "Nowy pracownik nie ma uprawnień do grupy gitlab.internal/phoenix.",
                "target_team": "IT Helpdesk / SysAdmin",
                "priority": "high",
                "status": "open",
                "created_by": "pracownik",
                "created_at": teraz,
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
                "created_at": teraz,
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
                "created_at": teraz,
            },
        ]

    def ensure_schema_and_seed(self) -> None:
        return

    def check_health(self) -> tuple[str, str]:
        return "ok", f"Baza w pamięci ({len(self.documents)} dokumentów)"

    # pomocnicza zamiana slownika na obiekt UserInfo
    def _zamien_na_user_info(self, u: dict[str, Any]) -> UserInfo:
        return UserInfo(
            id=u["id"],
            username=u["username"],
            email=u.get("email", ""),
            full_name=u["full_name"],
            role=u["role"],
            department=u["department"],
            created_at=u.get("created_at"),
        )

    # szukamy uzytkownika po loginie razem z hashem hasla do sprawdzenia przy logowaniu
    def get_user_with_hash(self, username: str) -> Optional[tuple[UserInfo, str]]:
        for u in self.users.values():
            if u["username"].lower() == username.lower():
                return self._zamien_na_user_info(u), u["password_hash"]
        return None

    def get_user_by_id(self, user_id: str) -> Optional[UserInfo]:
        u = self.users.get(user_id)
        if u is None:
            return None
        return self._zamien_na_user_info(u)

    def list_users(self) -> list[UserInfo]:
        posortowani = sorted(self.users.values(), key=lambda x: x["created_at"])
        wynik = []
        for u in posortowani:
            wynik.append(self._zamien_na_user_info(u))
        return wynik

    def create_user(
        self, username: str, email: str, full_name: str, role: str, department: str, password_hash: str
    ) -> UserInfo:
        czysty_login = username.strip()
        czysty_email = email.strip().lower()

        # przechodzimy po wszystkich kontach i sprawdzamy czy login lub email nie sa juz zajete
        for istniejacy in self.users.values():
            if istniejacy["username"].strip().lower() == czysty_login.lower():
                raise ValueError("Użytkownik o podanym loginie już istnieje.")

            istniejacy_email = istniejacy.get("email", "").strip().lower()
            if czysty_email != "" and istniejacy_email == czysty_email:
                raise ValueError("Użytkownik o podanym adresie e-mail już istnieje.")

        nowe_id = str(uuid.uuid4())
        dane = {
            "id": nowe_id,
            "username": czysty_login,
            "email": czysty_email,
            "full_name": full_name.strip(),
            "role": role,
            "department": department.strip(),
            "password_hash": password_hash,
            "created_at": datetime.now(timezone.utc),
        }
        self.users[nowe_id] = dane
        return self._zamien_na_user_info(dane)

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
        if u is None:
            return None

        if email is not None:
            czysty_email = email.strip().lower()
            # sprawdzamy czy zaden inny uzytkownik nie ma juz przypisanego tego emaila
            if czysty_email != "":
                for inny_id, inny_u in self.users.items():
                    if inny_id != user_id:
                        inny_email = inny_u.get("email", "").strip().lower()
                        if inny_email == czysty_email:
                            raise ValueError("Użytkownik o podanym adresie e-mail już istnieje.")
            u["email"] = czysty_email

        if full_name is not None:
            u["full_name"] = full_name.strip()
        if role is not None:
            u["role"] = role
        if department is not None:
            u["department"] = department.strip()
        if password_hash is not None:
            u["password_hash"] = password_hash

        return self._zamien_na_user_info(u)

    def delete_user(self, user_id: str) -> bool:
        if user_id in self.users:
            del self.users[user_id]
            return True
        return False

    # pomocnicza zamiana slownika dokumentu na model DocumentInfo
    def _zamien_na_doc_info(self, d: dict[str, Any]) -> DocumentInfo:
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

    # zapisujemy nowy dokument oraz wszystkie jego fragmenty z wektorami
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
        teraz = datetime.now(timezone.utc)
        doc_id = str(uuid.uuid4())
        dok = {
            "id": doc_id,
            "title": title,
            "filename": filename,
            "author": author,
            "source_path": source_path,
            "content_type": content_type,
            "raw_content": raw_content,
            "status": "indexed",
            "chunk_count": len(chunks_with_embeddings),
            "created_at": teraz,
            "updated_at": teraz,
        }
        self.documents[doc_id] = dok

        indeks = 0
        for tresc, wektor in chunks_with_embeddings:
            self.chunks.append(
                {
                    "id": str(uuid.uuid4()),
                    "document_id": doc_id,
                    "chunk_index": indeks,
                    "content": tresc,
                    "embedding": wektor,
                    "metadata": {"title": title, "author": author, "source_path": source_path},
                }
            )
            indeks += 1

        return self._zamien_na_doc_info(dok)

    def list_documents(self) -> list[DocumentInfo]:
        posortowane = sorted(self.documents.values(), key=lambda d: d["updated_at"], reverse=True)
        wynik = []
        for d in posortowane:
            wynik.append(self._zamien_na_doc_info(d))
        return wynik

    def get_document(self, doc_id: str) -> Optional[DocumentDetail]:
        d = self.documents.get(doc_id)
        if d is None:
            return None

        powiazane_chunki = []
        for c in self.chunks:
            if c["document_id"] == doc_id:
                powiazane_chunki.append(c)
        powiazane_chunki.sort(key=lambda c: c["chunk_index"])

        pelny_tekst = d.get("raw_content", "")
        if pelny_tekst == "":
            czesci = []
            for c in powiazane_chunki:
                czesci.append(c["content"])
            pelny_tekst = "\n\n".join(czesci)

        lista_chunk_info = []
        for c in powiazane_chunki:
            lista_chunk_info.append(
                DocumentChunkInfo(id=c["id"], chunk_index=c["chunk_index"], content=c["content"])
            )

        podstawowe = self._zamien_na_doc_info(d).model_dump()
        return DocumentDetail(**podstawowe, raw_content=pelny_tekst, chunks=lista_chunk_info)

    def update_document(
        self,
        doc_id: str,
        title: Optional[str],
        author: Optional[str],
        raw_content: Optional[str],
        chunks_with_embeddings: Optional[list[tuple[str, list[float]]]],
    ) -> Optional[DocumentInfo]:
        d = self.documents.get(doc_id)
        if d is None:
            return None

        if title is not None:
            d["title"] = title
        if author is not None:
            d["author"] = author

        if raw_content is not None and chunks_with_embeddings is not None:
            d["raw_content"] = raw_content
            d["chunk_count"] = len(chunks_with_embeddings)

            # usuwamy stare fragmenty tego dokumentu i wstawiamy nowe
            pozostale = []
            for c in self.chunks:
                if c["document_id"] != doc_id:
                    pozostale.append(c)
            self.chunks = pozostale

            indeks = 0
            for tresc, wektor in chunks_with_embeddings:
                self.chunks.append(
                    {
                        "id": str(uuid.uuid4()),
                        "document_id": doc_id,
                        "chunk_index": indeks,
                        "content": tresc,
                        "embedding": wektor,
                        "metadata": {
                            "title": d["title"],
                            "author": d["author"],
                            "source_path": d["source_path"],
                        },
                    }
                )
                indeks += 1

        d["updated_at"] = datetime.now(timezone.utc)
        return self._zamien_na_doc_info(d)

    def delete_document(self, doc_id: str) -> bool:
        if doc_id not in self.documents:
            return False

        del self.documents[doc_id]
        pozostale = []
        for c in self.chunks:
            if c["document_id"] != doc_id:
                pozostale.append(c)
        self.chunks = pozostale
        return True

    # wyszukiwanie najbardziej podobnych fragmentow do wektora pytania
    def search_chunks(self, query_embedding: list[float], top_k: int) -> list[SourceChunk]:
        ocenione = []
        for ch in self.chunks:
            podobienstwo = _podobienstwo_cosinusowe(query_embedding, ch["embedding"])
            ocenione.append((podobienstwo, ch))

        ocenione.sort(key=lambda para: para[0], reverse=True)

        wyniki = []
        for podobienstwo, ch in ocenione[:top_k]:
            dok = self.documents.get(ch["document_id"], {})
            wyniki.append(
                SourceChunk(
                    chunk_id=ch["id"],
                    document_id=ch["document_id"],
                    document_title=dok.get("title", "Nieznany dokument"),
                    source_path=dok.get("source_path", ""),
                    author=dok.get("author", "System"),
                    similarity=round(float(podobienstwo), 4),
                    content=ch["content"],
                )
            )
        return wyniki

    # obsluga sesji i historii wiadomosci czatu
    def ensure_session(self, session_id: str) -> None:
        teraz = datetime.now(timezone.utc)
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "session_id": session_id,
                "created_at": teraz,
                "last_active_at": teraz,
            }
        else:
            self.sessions[session_id]["last_active_at"] = teraz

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
        wynik = []
        for m in self.messages:
            if m["session_id"] == session_id:
                wynik.append(
                    ChatMessageInfo(
                        id=m["id"],
                        role=m["role"],
                        content=m["content"],
                        sources=m["sources"],
                        created_at=m["created_at"],
                    )
                )
        return wynik

    # operacje na logach zapytan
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
        ostatnie = list(reversed(self.query_logs[-limit:]))
        wynik = []
        for wpis in ostatnie:
            wynik.append(QueryLogInfo(**wpis))
        return wynik

    def delete_query_log(self, log_id: str) -> bool:
        nowa_lista = []
        usunieto = False
        for wpis in self.query_logs:
            if wpis["id"] == log_id:
                usunieto = True
            else:
                nowa_lista.append(wpis)
        self.query_logs = nowa_lista
        return usunieto

    def clear_query_logs(self) -> int:
        ile = len(self.query_logs)
        self.query_logs = []
        return ile

    # operacje CRUD na zgloszeniach wsparcia
    def create_ticket(
        self,
        session_id: Optional[str],
        title: str,
        description: str,
        target_team: str,
        priority: str = "medium",
        created_by: str = "pracownik",
    ) -> TicketInfo:
        zgloszenie = {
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
        self.tickets.append(zgloszenie)
        return TicketInfo(**zgloszenie)

    def list_tickets(self) -> list[TicketInfo]:
        wynik = []
        for t in reversed(self.tickets):
            wynik.append(TicketInfo(**t))
        return wynik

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
        nowa_lista = []
        usunieto = False
        for t in self.tickets:
            if t["id"] == ticket_id:
                usunieto = True
            else:
                nowa_lista.append(t)
        self.tickets = nowa_lista
        return usunieto
