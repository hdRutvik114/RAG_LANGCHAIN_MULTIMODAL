
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    text as sql_text,
    UniqueConstraint,
    func,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    document_id: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )

    source: Mapped[str] = mapped_column(String(255), nullable=False)

    current_content_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )

    chunk_count: Mapped[int] = mapped_column(nullable=False, default=0)

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class DocumentAsset(Base):
    __tablename__ = "document_assets"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    asset_id: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )

    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("documents.document_id"),
        index=True,
        nullable=False,
    )

    page: Mapped[int | None] = mapped_column(nullable=True)

    asset_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )

    storage_key: Mapped[str] = mapped_column(
        String(1024), nullable=False
    )

    mime_type: Mapped[str] = mapped_column(
        String(127), nullable=False
    )

    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    asset_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        default=dict,
        server_default=sql_text("'{}'::jsonb"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "content_hash",
            "chunk_index",
            name="uq_document_chunk_version_index",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)

    vector_id: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, nullable=False
    )

    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("documents.document_id"),
        index=True,
        nullable=False,
    )

    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    chunk_index: Mapped[int] = mapped_column(nullable=False)

    text: Mapped[str] = mapped_column(Text, nullable=False)

    page: Mapped[int | None] = mapped_column(nullable=True)

    content_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="text",
        server_default=sql_text("'text'"),
    )

    asset_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("document_assets.asset_id"),
        nullable=True,
        index=True,
    )

    chunk_metadata: Mapped[dict] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        default=dict,
        server_default=sql_text("'{}'::jsonb"),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
