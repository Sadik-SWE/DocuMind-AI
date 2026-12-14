
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    BigInteger,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    Boolean
)

from sqlalchemy.orm import relationship

from app.db.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)

    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)

    file_type = Column(String(20), nullable=False)
    file_size = Column(BigInteger, nullable=False)

    status = Column(
        String(30),
        nullable=False,
        default="uploaded"
    )

    extracted_text = Column(Text, nullable=True)
    extracted_data = Column(JSON, nullable=True)

    validation_errors = Column(JSON, nullable=True)

    is_duplicate = Column(
        Boolean,
        nullable=False,
        default=False
    )

    # Celery background processing task ID
    task_id = Column(
        String(100),
        nullable=True,
        index=True
    )

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False
    )

    processing_history = relationship(
        "ProcessingHistory",
        back_populates="document",
        cascade="all, delete-orphan"
    )


class ProcessingHistory(Base):
    __tablename__ = "processing_history"

    id = Column(Integer, primary_key=True, index=True)

    document_id = Column(
        Integer,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False
    )

    action = Column(String(100), nullable=False)
    status = Column(String(30), nullable=False)

    message = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    document = relationship(
    "Document",
    back_populates="processing_history"
)