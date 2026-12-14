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
    TeamMessageInfo,
    TicketCommentInfo,
    TicketInfo,
    UnreadSummary,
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
                "role": "hr",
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
        pierwsze_id_ticketu = str(uuid.uuid4())
        drugie_id_ticketu = str(uuid.uuid4())
        self.tickets = [
            {
                "id": pierwsze_id_ticketu,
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
                "id": drugie_id_ticketu,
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

        # startowy komentarz pod jednym ze zgloszen
        self.ticket_comments = [
            {
                "id": str(uuid.uuid4()),
                "ticket_id": drugie_id_ticketu,
                "author_username": "admin",
                "author_name": "Krystian Wychowaniec",
                "author_role": "admin",
                "content": "Przyjęte do realizacji — przygotowujemy instrukcję konfiguracji WireGuard dla Ubuntu 24.04.",
                "created_at": teraz,
            }
        ]

        # startowe wiadomosci na czacie miedzy pracownikami
        self.team_messages = [
            {
                "id": str(uuid.uuid4()),
                "channel": "ogólny",
                "sender_username": "admin",
                "sender_name": "Krystian Wychowaniec",
                "recipient_username": None,
                "content": "Witamy na firmowym komunikatorze OfficePulse! Tutaj możecie pisać na kanałach działowych lub wysyłać wiadomości prywatne.",
                "is_read": False,
                "read_at": None,
                "created_at": teraz,
            },
            {
                "id": str(uuid.uuid4()),
                "channel": "DevOps",
                "sender_username": "pracownik",
                "sender_name": "Anna Nowak",
                "recipient_username": None,
                "content": "Czy klaster staging-k8s ma dzisiaj planowane okno serwisowe?",
                "is_read": False,
                "read_at": None,
                "created_at": teraz,
            },
        ]
        # slownik odczytow wiadomosci: message_id -> {reader_username: czas_odczytu}
        self.team_message_reads: dict[str, dict[str, datetime]] = {}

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
            category=d.get("category", "Ogólne"),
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
        category: str = "Ogólne",
    ) -> DocumentInfo:
        teraz = datetime.now(timezone.utc)
        doc_id = str(uuid.uuid4())
        dok = {
            "id": doc_id,
            "title": title,
            "filename": filename,
            "author": author,
            "category": category,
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
                    "metadata": {
                        "title": title,
                        "author": author,
                        "category": category,
                        "source_path": source_path,
                    },
                }
            )
            indeks += 1

        return self._zamien_na_doc_info(dok)

    def list_documents(self, category: Optional[str] = None) -> list[DocumentInfo]:
        posortowane = sorted(self.documents.values(), key=lambda d: d["updated_at"], reverse=True)
        wynik = []
        for d in posortowane:
            if category is not None and category != "" and category.lower() != "all":
                if d.get("category", "Ogólne").lower() != category.lower():
                    continue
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
        category: Optional[str] = None,
    ) -> Optional[DocumentInfo]:
        d = self.documents.get(doc_id)
        if d is None:
            return None

        if title is not None:
            d["title"] = title
        if author is not None:
            d["author"] = author
        if category is not None:
            d["category"] = category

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
                            "category": d.get("category", "Ogólne"),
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

    # wyszukiwanie najbardziej podobnych fragmentow do wektora pytania (opcjonalnie w jednej kategorii)
    def search_chunks(
        self, query_embedding: list[float], top_k: int, category: Optional[str] = None
    ) -> list[SourceChunk]:
        ocenione = []
        for ch in self.chunks:
            dok = self.documents.get(ch["document_id"], {})
            if category is not None and category != "" and category.lower() != "all":
                if dok.get("category", "Ogólne").lower() != category.lower():
                    continue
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
                    category=dok.get("category", "Ogólne"),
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

    # pomocnicza metoda liczaca komentarze dla wybranego zgloszenia
    def _policz_komentarze(self, ticket_id: str) -> int:
        ile = 0
        for kom in self.ticket_comments:
            if kom["ticket_id"] == ticket_id:
                ile += 1
        return ile

    def list_tickets(self) -> list[TicketInfo]:
        wynik = []
        for t in reversed(self.tickets):
            wynik.append(TicketInfo(**t, comment_count=self._policz_komentarze(t["id"])))
        return wynik

    def get_ticket(self, ticket_id: str) -> Optional[TicketInfo]:
        for t in self.tickets:
            if t["id"] == ticket_id:
                return TicketInfo(**t, comment_count=self._policz_komentarze(t["id"]))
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
                return TicketInfo(**t, comment_count=self._policz_komentarze(t["id"]))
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
        if usunieto:
            pozostale_kom = []
            for kom in self.ticket_comments:
                if kom["ticket_id"] != ticket_id:
                    pozostale_kom.append(kom)
            self.ticket_comments = pozostale_kom
        return usunieto

    # komentarze / watek pod zgloszeniem
    def list_ticket_comments(self, ticket_id: str) -> list[TicketCommentInfo]:
        wynik = []
        for kom in self.ticket_comments:
            if kom["ticket_id"] == ticket_id:
                wynik.append(TicketCommentInfo(**kom))
        return wynik

    def get_ticket_comment(self, comment_id: str) -> Optional[TicketCommentInfo]:
        for kom in self.ticket_comments:
            if kom["id"] == comment_id:
                return TicketCommentInfo(**kom)
        return None

    def add_ticket_comment(
        self,
        ticket_id: str,
        author_username: str,
        author_name: str,
        author_role: str,
        content: str,
    ) -> TicketCommentInfo:
        nowy = {
            "id": str(uuid.uuid4()),
            "ticket_id": ticket_id,
            "author_username": author_username,
            "author_name": author_name,
            "author_role": author_role,
            "content": content,
            "created_at": datetime.now(timezone.utc),
        }
        self.ticket_comments.append(nowy)
        return TicketCommentInfo(**nowy)

    def delete_ticket_comment(self, comment_id: str) -> bool:
        nowa_lista = []
        usunieto = False
        for kom in self.ticket_comments:
            if kom["id"] == comment_id:
                usunieto = True
            else:
                nowa_lista.append(kom)
        self.ticket_comments = nowa_lista
        return usunieto

    # pomocnicza metoda budujaca TeamMessageInfo razem ze statusem odczytania (Sent / Seen)
    def _zbuduj_team_message(self, msg: dict[str, Any]) -> TeamMessageInfo:
        odczyty = self.team_message_reads.get(msg["id"], {})
        seen_by = []
        ostatni_odczyt = msg.get("read_at")
        for czytelnik, czas in odczyty.items():
            if czytelnik.lower() != msg["sender_username"].lower():
                seen_by.append(czytelnik)
                if ostatni_odczyt is None or czas > ostatni_odczyt:
                    ostatni_odczyt = czas
        seen_by.sort()
        czy_odczytane = bool(msg.get("is_read", False)) or len(seen_by) > 0
        return TeamMessageInfo(
            id=msg["id"],
            channel=msg["channel"],
            sender_username=msg["sender_username"],
            sender_name=msg["sender_name"],
            recipient_username=msg["recipient_username"],
            content=msg["content"],
            is_read=czy_odczytane,
            read_at=ostatni_odczyt if czy_odczytane else None,
            seen_by=seen_by,
            created_at=msg["created_at"],
        )

    # system komunikacji miedzy pracownikami (kanaly zespolowe i wiadomosci prywatne)
    def list_team_messages(
        self,
        channel: Optional[str] = None,
        direct_with: Optional[str] = None,
        current_username: Optional[str] = None,
        limit: int = 100,
    ) -> list[TeamMessageInfo]:
        wynik = []
        for msg in self.team_messages:
            if direct_with is not None and direct_with != "" and current_username is not None:
                # rozmowa prywatna 1 na 1 miedzy current_username i direct_with
                nadawca = msg["sender_username"].lower()
                odbiorca = (msg["recipient_username"] or "").lower()
                ja = current_username.lower()
                drugi = direct_with.lower()
                if (nadawca == ja and odbiorca == drugi) or (nadawca == drugi and odbiorca == ja):
                    wynik.append(self._zbuduj_team_message(msg))
            else:
                # wiadomosci grupowe na wybranym kanale
                docelowy_kanal = (channel or "ogólny").lower()
                if msg["recipient_username"] is None and msg["channel"].lower() == docelowy_kanal:
                    wynik.append(self._zbuduj_team_message(msg))
        return wynik[-limit:]

    def get_team_message(self, message_id: str) -> Optional[TeamMessageInfo]:
        for msg in self.team_messages:
            if msg["id"] == message_id:
                return self._zbuduj_team_message(msg)
        return None

    def create_team_message(
        self,
        channel: str,
        sender_username: str,
        sender_name: str,
        content: str,
        recipient_username: Optional[str] = None,
    ) -> TeamMessageInfo:
        nowa = {
            "id": str(uuid.uuid4()),
            "channel": channel,
            "sender_username": sender_username,
            "sender_name": sender_name,
            "recipient_username": recipient_username,
            "content": content,
            "is_read": False,
            "read_at": None,
            "created_at": datetime.now(timezone.utc),
        }
        self.team_messages.append(nowa)
        return self._zbuduj_team_message(nowa)

    def mark_team_messages_read(
        self,
        reader_username: str,
        channel: Optional[str] = None,
        direct_with: Optional[str] = None,
    ) -> int:
        teraz = datetime.now(timezone.utc)
        ja = reader_username.lower()
        oznaczono = 0

        for msg in self.team_messages:
            if msg["sender_username"].lower() == ja:
                continue

            pasuje = False
            if direct_with is not None and direct_with != "":
                odbiorca = (msg["recipient_username"] or "").lower()
                if msg["sender_username"].lower() == direct_with.lower() and odbiorca == ja:
                    pasuje = True
            else:
                docelowy_kanal = (channel or "ogólny").lower()
                if msg["recipient_username"] is None and msg["channel"].lower() == docelowy_kanal:
                    pasuje = True

            if not pasuje:
                continue

            odczyty = self.team_message_reads.setdefault(msg["id"], {})
            juz_odczytal = any(k.lower() == ja for k in odczyty.keys())
            if not juz_odczytal:
                odczyty[reader_username] = teraz
                oznaczono += 1

            if msg["recipient_username"] is not None and not msg.get("is_read", False):
                msg["is_read"] = True
                msg["read_at"] = teraz

        return oznaczono

    def get_unread_team_summary(self, username: str) -> UnreadSummary:
        ja = username.lower()
        direct_unread: dict[str, int] = {}
        channel_unread: dict[str, int] = {}
        nieprzeczytane: list[TeamMessageInfo] = []

        for msg in self.team_messages:
            if msg["sender_username"].lower() == ja:
                continue

            odczyty = self.team_message_reads.get(msg["id"], {})
            juz_odczytal = any(k.lower() == ja for k in odczyty.keys())

            if msg["recipient_username"] is not None:
                if msg["recipient_username"].lower() != ja:
                    continue
                if msg.get("is_read", False) or juz_odczytal:
                    continue
                nadawca = msg["sender_username"]
                direct_unread[nadawca] = direct_unread.get(nadawca, 0) + 1
                nieprzeczytane.append(self._zbuduj_team_message(msg))
            else:
                if juz_odczytal:
                    continue
                kanal = msg["channel"]
                channel_unread[kanal] = channel_unread.get(kanal, 0) + 1
                nieprzeczytane.append(self._zbuduj_team_message(msg))

        najnowsze = list(reversed(nieprzeczytane))[:5]
        return UnreadSummary(
            total_unread=len(nieprzeczytane),
            direct_unread=direct_unread,
            channel_unread=channel_unread,
            latest_messages=najnowsze,
        )

    def delete_team_message(self, message_id: str) -> bool:
        nowa_lista = []
        usunieto = False
        for msg in self.team_messages:
            if msg["id"] == message_id:
                usunieto = True
            else:
                nowa_lista.append(msg)
        self.team_messages = nowa_lista
        if usunieto:
            self.team_message_reads.pop(message_id, None)
        return usunieto
