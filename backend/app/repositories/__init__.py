from app.config import settings
from app.repositories.memory_store import InMemoryStore
from app.repositories.postgres_store import PostgresStore


def create_store() -> InMemoryStore | PostgresStore:
    if settings.database_url.startswith("memory://"):
        return InMemoryStore()
    return PostgresStore(settings.database_url)


__all__ = ["InMemoryStore", "PostgresStore", "create_store"]
