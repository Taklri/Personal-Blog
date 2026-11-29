from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from datetime import UTC, datetime

from backend.auth import require_admin
from backend.db import get_session
from backend.models import Post, PostCreate, PostUpdate
from backend.utils import slugify

router = APIRouter(prefix="/posts", tags=["posts"])

@router.post("", response_model=Post, status_code=201, dependencies=[Depends(require_admin)])
def create_post(data: PostCreate, session: Session = Depends(get_session)):
    base = slugify(data.title)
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

@router.get("", response_model=list[Post])
def list_posts(
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session)
):
    posts = session.exec(
        select(Post)
        .where(Post.published == True)
        .order_by(Post.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return posts

@router.get("/drafts", response_model=list[Post], dependencies=[Depends(require_admin)])
def list_drafts(
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session)
    ):
    drafts = session.exec(
        select(Post).
        where(Post.published == False).
        order_by(Post.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return drafts

@router.get("/{slug}", response_model=Post)
def get_post(slug: str, session: Session = Depends(get_session)):
    post = session.exec(select(Post).where(Post.slug == slug, Post.published == True)).first()
    
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post

@router.patch("/{post_id}", response_model=Post, dependencies=[Depends(require_admin)])
def update_post(post_id: int, data: PostUpdate, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None: 
        raise HTTPException(status_code=404, detail = "Post not found")
    
    changes = data.model_dump(exclude_unset=True)
    post.sqlmodel_update(changes)
    post.updated_at = datetime.now(UTC)
    
    session.add(post)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="A post with this slug already exist")
    session.refresh(post)
    return post

@router.delete("/{post_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_post(post_id: int, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    session.delete(post)
    session.commit()