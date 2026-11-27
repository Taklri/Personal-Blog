from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlmodel import Session, SQLModel, select

from backend.db import engine, get_session
from backend.models import Post, PostCreate, PostUpdate

@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield

app = FastAPI(lifespan=lifespan)


@app.get("/")
def home():
    return {"text": "Hello World"}


@app.get("/health/db")
def health_db(session: Session = Depends(get_session)):
    session.exec(text("SELECT 1"))
    return {"database": "ok"}

@app.post("/posts", response_model=Post, status_code=201)
def create_post(data: PostCreate, session: Session = Depends(get_session)):
    post = Post.model_validate(data)
    session.add(post)
    session.commit()
    session.refresh(post)
    return post

@app.get("/posts", response_model=list[Post])
def list_posts(session: Session = Depends(get_session)):
    posts = session.exec(select(Post).where(Post.published == True)).all()
    return posts

@app.get("/posts/{slug}", response_model=Post)
def get_post(slug: str, session: Session = Depends(get_session)):
    post = session.exec(select(Post).where(Post.slug == slug)).first()
    
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post

@app.patch("/posts/{post_id}", response_model=Post)
def update_post(post_id: int, data: PostUpdate, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None: 
        raise HTTPException(status_code=404, detail = "Post not found")
    
    changes = data.model_dump(exclude_unset=True)
    post.sqlmodel_update(changes)
    
    session.add(post)
    session.commit()
    session.refresh(post)
    return post

@app.delete("/posts/{post_id}", status_code=204)
def delete_post(post_id: int, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    session.delete(post)
    session.commit()