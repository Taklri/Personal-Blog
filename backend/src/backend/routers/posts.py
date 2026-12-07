from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from backend.auth import require_admin
from backend.config import settings
from backend.db import get_session
from backend.models import Post, PostCreate, PostRead, PostUpdate, Category, CategorySlug
from backend.storage import Storage, detect_image_type, get_optional_storage, get_storage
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
        raise HTTPException(status_code=409, detail="A post with this slug already exists")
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
    session.commit()
    session.refresh(post)
    return post

@router.delete("/{post_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete_post(
    post_id: int,
    session: Session = Depends(get_session),
    storage: Storage | None = Depends(get_optional_storage),
):
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    cover_image_url = post.cover_image_url
    session.delete(post)
    session.commit()
    if cover_image_url and storage:
        storage.delete(cover_image_url)


@router.put("/{post_id}/cover", response_model=PostRead, dependencies=[Depends(require_admin)])
def upload_cover(
    post_id: int,
    file: UploadFile,
    session: Session = Depends(get_session),
    storage: Storage = Depends(get_storage),
):
    """Upload (or replace) a post's cover image. Send it as multipart form field "file"."""
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    data = file.file.read(settings.max_cover_bytes + 1)
    if len(data) > settings.max_cover_bytes:
        raise HTTPException(status_code=413, detail="Image is larger than 5 MB")
    image_type = detect_image_type(data)
    if image_type is None:
        raise HTTPException(status_code=415, detail="Cover must be a JPEG, PNG or WebP image")

    old_cover_url = post.cover_image_url
    post.cover_image_url = storage.upload(data, *image_type)
    post.updated_at = datetime.now(UTC)
    session.add(post)
    session.commit()
    session.refresh(post)
    if old_cover_url:
        storage.delete(old_cover_url)
    return post


@router.delete("/{post_id}/cover", response_model=PostRead, dependencies=[Depends(require_admin)])
def remove_cover(
    post_id: int,
    session: Session = Depends(get_session),
    storage: Storage | None = Depends(get_optional_storage),
):
    """Remove a post's cover image."""
    post = session.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    old_cover_url = post.cover_image_url
    post.cover_image_url = None
    post.updated_at = datetime.now(UTC)
    session.add(post)
    session.commit()
    session.refresh(post)
    if old_cover_url and storage:
        storage.delete(old_cover_url)
    return post