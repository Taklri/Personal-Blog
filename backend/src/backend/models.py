from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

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
    
class PostCreate(SQLModel): 
    title: str
    slug: str | None = None
    content: str
    published: bool = False

class PostUpdate(SQLModel):
    title: str | None = None
    slug: str | None = None
    content: str | None = None
    published: bool | None = None