from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlmodel import Session

from backend.routers import posts, categories

from backend.db import get_session

from fastapi.middleware.cors import CORSMiddleware
from backend.config import settings

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)

app.include_router(posts.router)
app.include_router(categories.router)

@app.get("/")
def home():
    return {"text": "Hello World"}


@app.get("/health/db")
def health_db(session: Session = Depends(get_session)):
    session.exec(text("SELECT 1"))
    return {"database": "ok"}