
"""Tables that live on every tenant shard (same schema, different data on each shard).
"""
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class ShardingBase(DeclarativeBase):
    pass


class ShardedBook(ShardingBase):
    __tablename__ = "sharded_books"

    __table_args__ = (
        CheckConstraint(
            "tenant_id >= 1",
            name="ck_sharded_books_tenant_id_positive",
        ),
        CheckConstraint(
            "length(trim(title)) >= 2",
            name="ck_sharded_books_title_not_blank",
        ),
        CheckConstraint(
            "length(trim(author)) >= 2",
            name="ck_sharded_books_author_not_blank",
        ),
        Index("ix_sharded_books_tenant_id", "tenant_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    author: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
