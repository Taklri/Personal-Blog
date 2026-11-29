from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlmodel import Session, SQLModel, select

from backend.db import engine, get_session
from backend.models import Post, PostCreate, PostUpdate

from sqlalchemy.exc import IntegrityError

from backend.utils import slugify

from backend.auth import require_admin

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

@app.post("/posts", response_model=Post, status_code=201, dependencies=[Depends(require_admin)])
def create_post(data: PostCreate, session: Session = Depends(get_session)):
    base = slugify(data.slug or data.title)
    slug = base
    n=2
    
    while session.exec(select(Post).where(Post.slug == slug)).first():
        slug = f"{base}-{n}"
        n += 1
    
    post = Post.model_validate(data, update={"slug": slug})
    session.add(post)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="A post with this slug already exist")
    session.refresh(post)
    return post

@app.get("/posts", response_model=list[Post])
def list_posts(session: Session = Depends(get_session)):
    posts = session.exec(select(Post).where(Post.published == True)).all()
    return posts

@app.get("/posts/{slug}", response_model=Post)
def get_post(slug: str, session: Session = Depends(get_session)):
    post = session.exec(select(Post).where(Post.slug == slug, Post.published == True)).first()
    
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post

@app.patch("/posts/{post_id}", response_model=Post, dependencies=[Depends(require_admin)])
def update_post(post_id: int, data: PostUpdate, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None: 
        raise HTTPException(status_code=404, detail = "Post not found")
    
    changes = data.model_dump(exclude_unset=True)
    if "slug" in changes:
        changes["slug"] = slugify(changes["slug"])
    post.sqlmodel_update(changes)
    
    session.add(post)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="A post with this slug already exist")
    session.refresh(post)
    return post

@app.delete("/posts/{post_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_post(post_id: int, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    session.delete(post)
    session.commit()