from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse

from alembic.config import Config
from alembic import command

from .routers import auth, customers


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Run database migrations when the application starts
    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")

    yield


app = FastAPI(
    title="UPLIFE API",
    lifespan=lifespan
)

app.include_router(auth.router)
app.include_router(customers.router)

PAGE = Path(__file__).resolve().parents[2] / "frontend" / "UPLIFE_v4.html"


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(PAGE)