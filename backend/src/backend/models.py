from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel, Relationship
from enum import Enum

class CategorySlug(str, Enum):
    personal = "personal"
    achievements = "achievements"
    career = "career"
    
class PostCategoryLink(SQLModel, table=True):
    post_id: int | None = Field(default=None, foreign_key="post.id", primary_key=True, ondelete="CASCADE")
    category_id: int | None = Field(default=None, foreign_key="category.id", primary_key=True, ondelete="CASCADE")


class Category(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    slug: str = Field(unique=True, index=True)
    
    posts: list["Post"] = Relationship(back_populates="categories", link_model=PostCategoryLink)

class Post(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    slug: str = Field(unique=True, index=True)
    content: str
    published: bool = False
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_type=DateTime(timezone=True),
    )
    updated_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=True)
    )
    categories: list[Category] = Relationship(back_populates="posts", link_model=PostCategoryLink)
    

class CategoryRead(SQLModel):
    name: str
    slug: str

class PostRead(SQLModel):
    id: int
    title: str
    slug: str
    content: str
    published: bool
    created_at: datetime
    updated_at: datetime | None
    categories: list[CategoryRead] = []
    
class PostCreate(SQLModel): 
    title: str
    content: str
    published: bool = False
    categories: list[CategorySlug] = []

class PostUpdate(SQLModel):
    title: str | None = None
    content: str | None = None
    published: bool | None = None
    categories: list[CategorySlug] | None = None