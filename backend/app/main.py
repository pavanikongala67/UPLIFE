from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from .routers import auth

app = FastAPI(title="UPLIFE API")
app.include_router(auth.router)
PAGE = Path(__file__).resolve().parents[2] / "frontend" / "UPLIFE_v4.html"

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(PAGE)
