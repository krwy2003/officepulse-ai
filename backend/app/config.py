from pydantic import ConfigDict
from pydantic_settings import BaseSettings


# podstawowa konfiguracja aplikacji, wartosci mozna nadpisac przez zmienne srodowiskowe
class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    app_name: str = "OfficePulse AI"
    app_version: str = "0.2.0-mvp"
    database_url: str = "postgresql://officepulse:officepulse@db:5432/officepulse"
    ollama_base_url: str = "http://ollama:11434"
    ollama_chat_model: str = "llama3.2:1b"
    ollama_embed_model: str = "all-minilm"
    embedding_dim: int = 384
    similarity_threshold: float = 0.22
    top_k_chunks: int = 4
    chunk_size: int = 550
    chunk_overlap: int = 80
    seed_docs_dir: str = "/app/seed_docs"
    auth_secret: str = "officepulse-mvp-secret-key-change-in-prod"
    token_ttl_seconds: int = 86400


settings = Settings()
