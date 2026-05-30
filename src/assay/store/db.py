"""The SQLite metadata schema (SQLModel) plus engine and session helpers.

This is the persistence model from rag-plan/03-data-model-and-api.md section 1. SQLite holds
the relational metadata that ties everything together. Vectors and chunk text live elsewhere,
in the vector store and the blob cache. IDs are random UUID4 hex, and the JSON-ish fields use
a JSON column.

You can see the central design choice right here. A GoldSpan points at a document_id, never
at a chunk. Re-chunking writes fresh (start_char, end_char) spans on new ChunkRecord rows,
and we recompute relevance by overlapping those against the same gold spans. No re-labeling
needed.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Column
from sqlalchemy.engine import Engine
from sqlmodel import Field, Session, SQLModel, create_engine

from assay.paths import db_path


def new_id() -> str:
    """A fresh random identifier (UUID4 hex)."""
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- tables


class Project(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    name: str
    created_at: datetime = Field(default_factory=utcnow)
    settings_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))


class Document(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    project_id: str = Field(foreign_key="project.id", index=True)
    filename: str
    content_hash: str = Field(index=True)
    mime: str = ""
    parser: str = ""
    parser_version: str = ""
    num_chars: int = 0
    structure_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)


class Query(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    project_id: str = Field(foreign_key="project.id", index=True)
    text: str
    source: str = "manual"  # 'manual' | 'synthetic'
    created_at: datetime = Field(default_factory=utcnow)


class GoldSpan(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    query_id: str = Field(foreign_key="query.id", index=True)
    document_id: str = Field(foreign_key="document.id", index=True)
    start_char: int
    end_char: int
    note: str = ""
    source: str = "manual"


class Experiment(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    project_id: str = Field(foreign_key="project.id", index=True)
    name: str
    config_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)


class Run(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    experiment_id: str = Field(foreign_key="experiment.id", index=True)
    status: str = "pending"  # pending | running | done | error
    started_at: datetime | None = None
    finished_at: datetime | None = None
    num_chunks: int = 0
    embed_ms: float = 0.0
    index_ms: float = 0.0
    total_cost_usd: float = 0.0
    content_fingerprint: str = Field(default="", index=True)
    error: str | None = None


class ChunkRecord(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    document_id: str = Field(foreign_key="document.id", index=True)
    ordinal: int
    start_char: int
    end_char: int
    num_tokens: int = 0
    text_ref: str = ""  # reference into the vector store / blob cache


class QueryResult(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    query_id: str = Field(foreign_key="query.id", index=True)
    query_ms: float = 0.0
    rerank_ms: float = 0.0


class Hit(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    query_result_id: str = Field(foreign_key="queryresult.id", index=True)
    chunk_id: str = Field(foreign_key="chunkrecord.id", index=True)
    rank: int
    dense_score: float | None = None
    bm25_score: float | None = None
    fused_score: float | None = None
    rerank_score: float | None = None
    is_relevant: bool = False


class Label(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    query_id: str = Field(foreign_key="query.id", index=True)
    run_id: str | None = Field(default=None, foreign_key="run.id", index=True)
    chunk_id: str | None = Field(default=None, foreign_key="chunkrecord.id", index=True)
    relevance: int = 0  # graded 0..3 for nDCG
    labeler: str = "human"  # 'human' | 'auto'


class RunMetric(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    run_id: str = Field(foreign_key="run.id", index=True)
    k: int
    recall: float | None = None
    precision: float | None = None
    mrr: float | None = None
    ndcg: float | None = None
    hit_rate: float | None = None
    f1: float | None = None


# --------------------------------------------------------------------------- engine/session

# One engine per database URL so tests pointing ASSAY_DATA_DIR at a temp dir get an isolated
# engine without leaking state between them.
_engines: dict[str, Engine] = {}


def get_engine() -> Engine:
    url = f"sqlite:///{db_path()}"
    engine = _engines.get(url)
    if engine is None:
        engine = create_engine(url, connect_args={"check_same_thread": False})
        _engines[url] = engine
    return engine


def init_db() -> None:
    """Create all tables for the current data directory if they don't exist."""
    SQLModel.metadata.create_all(get_engine())


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a session bound to the current engine."""
    with Session(get_engine()) as session:
        yield session
