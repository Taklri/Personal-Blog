from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlmodel import Session

from backend.routers import posts

from backend.db import get_session

app = FastAPI()
app.include_router(posts.router)


@app.get("/")
def home():
    return {"text": "Hello World"}


@app.get("/health/db")
def health_db(session: Session = Depends(get_session)):
    session.exec(text("SELECT 1"))
    return {"database": "ok"}