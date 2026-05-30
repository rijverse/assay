"""The core data types the engine passes around.

These are plain dataclasses that move through the pipeline: load, chunk, embed, retrieve,
rerank, score. They stay separate from the SQLModel tables in assay.store.db on purpose. The
engine never touches the database, which is what lets us import and unit-test it on its own.

One invariant matters more than any other. Every Chunk and every GoldSpan keeps a
(start_char, end_char) span pointing back into the source Document text. We decide relevance
by checking whether those spans overlap, so the ground truth still holds after you re-chunk.
The reasoning lives in rag-plan/04-evaluation-methodology.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Heading:
    """A heading we found in a document, plus where it sits in the canonical text."""

    level: int
    text: str
    start_char: int
    end_char: int


@dataclass(frozen=True)
class PageSpan:
    """The character range covered by one source page, e.g. a PDF page."""

    page: int
    start_char: int
    end_char: int


@dataclass(frozen=True)
class TableRegion:
    """A stretch of text we think is a table, so we can flag parse quality later."""

    start_char: int
    end_char: int
    note: str = ""


@dataclass
class DocStructure:
    """What we know about a document's shape: headings, pages and tables.

    Every offset indexes into Document.text.
    """

    headings: list[Heading] = field(default_factory=list)
    pages: list[PageSpan] = field(default_factory=list)
    tables: list[TableRegion] = field(default_factory=list)


@dataclass
class Document:
    """A parsed source document: the canonical text plus its structure.

    The persistence layer fills in id. Loaders leave it empty.
    """

    text: str
    structure: DocStructure = field(default_factory=DocStructure)
    id: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def num_chars(self) -> int:
        return len(self.text)


@dataclass
class Chunk:
    """A unit of retrieval that remembers where it came from in the source document."""

    text: str
    doc_id: str
    start_char: int
    end_char: int
    num_tokens: int = 0
    ordinal: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class GoldSpan:
    """A range in a source document that holds the answer. This is our ground truth."""

    doc_id: str
    start_char: int
    end_char: int


@dataclass
class Hit:
    """A retrieved chunk at a given rank, with whatever scores produced it."""

    chunk: Chunk
    rank: int
    scores: dict[str, float] = field(default_factory=dict)
