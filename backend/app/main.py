from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import auth, chat, documents, logs, system, team_chat, tickets, users
from app.services.seeder import seed_initial_documents


# przy uruchomieniu serwera sprawdzamy baze danych i ladujemy startowe dokumenty
@asynccontextmanager
async def lifespan(app: FastAPI):
    await seed_initial_documents()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Lokalny asystent AI (RAG) wspierający zespoły IT oraz onboarding.",
    lifespan=lifespan,
)

# zezwalamy frontendowi React na wysylanie zapytan do naszego API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# podpinamy wszystkie moduly z endpointami
app.include_router(system.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(tickets.router)
app.include_router(team_chat.router)
app.include_router(logs.router)
