from app.config import settings
from app.repositories.memory_store import InMemoryStore
from app.repositories.postgres_store import PostgresStore


# wybieramy baze w pamieci dla testow albo normalny PostgreSQL dla dzialajacej aplikacji
def create_store():
    if settings.database_url.startswith("memory://"):
        return InMemoryStore()
    return PostgresStore(settings.database_url)
