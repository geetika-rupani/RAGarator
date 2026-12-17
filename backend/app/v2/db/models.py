"""V2 tables created in milestone M1.

Design notes (see the M1 design doc):
- Text positions: a segment stores only offsets into Document.canonical_text;
  the text itself is canonical_text[char_start:char_end], never duplicated.
- metric_results rows carry a `family` so ground-truth, LLM-judged, human and
  performance metrics are always stored and shown separately.
- runs/metric_results are created now so the schema is right; the experiment
  runner fills them in M5.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.v2.db.base import Base, new_id, utcnow


class BlockType(str, enum.Enum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    TABLE = "table"
    PAGE = "page"


class RunStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class MetricFamily(str, enum.Enum):
    GROUND_TRUTH = "ground_truth"
    LLM_JUDGE = "llm_judge"
    HUMAN = "human"
    PERFORMANCE = "performance"


def _str_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    # Stored as VARCHAR + CHECK constraint (portable across SQLite/Postgres),
    # using the enum *values* ("ground_truth"), not member names.
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [m.value for m in members],
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(127))
    size_bytes: Mapped[int] = mapped_column(Integer)
    # Not unique: duplicates are reported to the user, not rejected.
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str] = mapped_column(String(512))
    canonical_text: Mapped[str] = mapped_column(Text)
    char_count: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    segments: Mapped[list["DocumentSegment"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentSegment.ordinal",
    )


class DocumentSegment(Base):
    __tablename__ = "document_segments"
    __table_args__ = (
        UniqueConstraint("document_id", "ordinal", name="uq_document_segments_document_ordinal"),
        CheckConstraint("char_start >= 0", name="char_start_non_negative"),
        CheckConstraint("char_end >= char_start", name="char_range_valid"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    ordinal: Mapped[int] = mapped_column(Integer)
    page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    block_type: Mapped[BlockType] = mapped_column(_str_enum(BlockType, "block_type"))
    char_start: Mapped[int] = mapped_column(Integer)
    char_end: Mapped[int] = mapped_column(Integer)

    document: Mapped[Document] = relationship(back_populates="segments")

    @property
    def text(self) -> str:
        return self.document.canonical_text[self.char_start : self.char_end]


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    runs: Mapped[list["Run"]] = relationship(
        back_populates="experiment", cascade="all, delete-orphan"
    )


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), index=True
    )
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    config_hash: Mapped[str] = mapped_column(String(64), index=True)
    # Datasets arrive in M2; until then these stay nullable plain columns.
    dataset_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    dataset_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    status: Mapped[RunStatus] = mapped_column(
        _str_enum(RunStatus, "run_status"), default=RunStatus.QUEUED
    )
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    code_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    experiment: Mapped[Experiment] = relationship(back_populates="runs")
    metric_results: Mapped[list["MetricResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class MetricResult(Base):
    __tablename__ = "metric_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    # NULL example_id = aggregate over the whole dataset.
    example_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    metric: Mapped[str] = mapped_column(String(64))
    k: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    family: Mapped[MetricFamily] = mapped_column(_str_enum(MetricFamily, "metric_family"))
    # NULL value = metric undefined for this example (e.g. no relevant evidence).
    value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    details_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    run: Mapped[Run] = relationship(back_populates="metric_results")
