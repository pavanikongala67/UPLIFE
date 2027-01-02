
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from alembic.config import Config
from alembic import command

from .routers import (
    auth,
    customers,
    medicines,
    notifications,
    documents,
    medicine_verification,
    health_card,
    emergency,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")
    yield


app = FastAPI(
    title="UPLIFE API",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(medicines.router)
app.include_router(notifications.router)
app.include_router(documents.router)
app.include_router(medicine_verification.router)
app.include_router(health_card.router)
app.include_router(emergency.router)


PAGE = Path(__file__).resolve().parents[2] / "frontend" / "UPLIFE_v4.html"


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(PAGE)

