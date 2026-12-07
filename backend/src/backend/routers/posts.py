from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from datetime import UTC, datetime

from backend.auth import require_admin
from backend.db import get_session
from backend.models import Post, PostCreate, PostRead, PostUpdate, Category, CategorySlug
from backend.utils import slugify

router = APIRouter(prefix="/posts", tags=["posts"])

def get_categories(session: Session, slugs: list[CategorySlug]) -> list[Category]:
    wanted = [s.value for s in slugs]
    return list(session.exec(select(Category).where(Category.slug.in_(wanted))).all())

@router.post("", response_model=PostRead, status_code=201, dependencies=[Depends(require_admin)])
def create_post(data: PostCreate, session: Session = Depends(get_session)):
    base = slugify(data.title)
    slug = base
    n=2
    
    while session.exec(select(Post).where(Post.slug == slug)).first():
        slug = f"{base}-{n}"
        n += 1
    
    post = Post.model_validate(data.model_dump(exclude={"categories"}), update={"slug": slug})
    post.categories = get_categories(session, data.categories)
    session.add(post)   
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="A post with this slug already exist")
    session.refresh(post)
    return post

@router.get("", response_model=list[PostRead])
def list_posts(
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    category: CategorySlug | None = None,
):
    query = select(Post).where(Post.published == True)
    if category:
        query = query.where(Post.categories.any(Category.slug == category.value))
    posts = session.exec(
        query.order_by(Post.created_at.desc()).offset(offset).limit(limit)
    ).all()

    return posts

@router.get("/drafts", response_model=list[PostRead], dependencies=[Depends(require_admin)])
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

@router.get("/{slug}", response_model=PostRead)
def get_post(slug: str, session: Session = Depends(get_session)):
    post = session.exec(select(Post).where(Post.slug == slug, Post.published == True)).first()
    
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    return post

@router.patch("/{post_id}", response_model=PostRead, dependencies=[Depends(require_admin)])
def update_post(post_id: int, data: PostUpdate, session: Session = Depends(get_session)):
    post = session.get(Post, post_id)
    if post is None: 
        raise HTTPException(status_code=404, detail = "Post not found")
    
    changes = data.model_dump(exclude_unset=True)
    category_slugs = changes.pop("categories", None)
    post.sqlmodel_update(changes)
    if category_slugs is not None:
        post.categories = get_categories(session, category_slugs)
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