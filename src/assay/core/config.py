"""Pydantic config models. These are the serializable definition of an Experiment.

An ExperimentConfig, together with the document content hashes and the library versions, is
enough to reproduce a run. The caching keys come from slices of it. The chunk cache keys on
the loader and chunker, the embedding cache keys on the embedder and the text only, and so
on. That is what makes tweaking one knob and re-running feel instant.

The chunker field is a discriminated union on name, so the UI can show the right form for
each chunker and the JSON round-trips without losing anything. The chunker, embedder and
retriever implementations land in later milestones. We define their config schemas now so
the overall shape of an experiment stays stable from M0.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------------------------------- loaders


class LoaderConfig(BaseModel):
    """How to turn source files into canonical text.

    name="auto" picks a loader by file extension. A concrete name forces a specific one.
    """

    name: str = "auto"


# --------------------------------------------------------------------------- chunkers


class _ChunkerBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FixedChunkerConfig(_ChunkerBase):
    name: Literal["fixed"] = "fixed"
    chunk_tokens: int = Field(default=512, ge=1)
    overlap_tokens: int = Field(default=64, ge=0)


class RecursiveChunkerConfig(_ChunkerBase):
    name: Literal["recursive"] = "recursive"
    chunk_tokens: int = Field(default=512, ge=1)
    overlap_tokens: int = Field(default=64, ge=0)


class SentenceChunkerConfig(_ChunkerBase):
    name: Literal["sentence"] = "sentence"
    max_tokens: int = Field(default=256, ge=1)
    overlap_sentences: int = Field(default=1, ge=0)


class MarkdownChunkerConfig(_ChunkerBase):
    name: Literal["markdown"] = "markdown"
    chunk_tokens: int = Field(default=512, ge=1)


ChunkerConfig = Annotated[
    FixedChunkerConfig | RecursiveChunkerConfig | SentenceChunkerConfig | MarkdownChunkerConfig,
    Field(discriminator="name"),
]

# --------------------------------------------------------------------------- embedders


class EmbedderConfig(BaseModel):
    """Which embedding model and provider to use.

    Extra fields are allowed so each provider can carry its own parameters.
    """

    model_config = ConfigDict(extra="allow", protected_namespaces=())

    name: str = "fastembed"
    model: str = "BAAI/bge-small-en-v1.5"


# --------------------------------------------------------------------------- retrievers


class RetrieverConfig(BaseModel):
    """How to search. The default, exact, is brute-force cosine. We keep it as the default
    so recall numbers are not muddied by ANN approximation."""

    model_config = ConfigDict(extra="allow")

    mode: Literal["exact", "hnsw", "bm25", "hybrid"] = "exact"
    top_k: int = Field(default=10, ge=1)


# --------------------------------------------------------------------------- rerankers


class RerankerConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str


# --------------------------------------------------------------------------- experiment


class ExperimentConfig(BaseModel):
    """The full recipe that defines an Experiment, ready to serialize.

    The default is the baseline we pre-fill in the UI: recursive chunks of 512 tokens with 64
    overlap, the bge-small fastembed model, and exact cosine at top_k 10.
    """

    loader: LoaderConfig = Field(default_factory=LoaderConfig)
    chunker: ChunkerConfig = Field(default_factory=RecursiveChunkerConfig)
    embedder: EmbedderConfig = Field(default_factory=EmbedderConfig)
    retriever: RetrieverConfig = Field(default_factory=RetrieverConfig)
    reranker: RerankerConfig | None = None


DEFAULT_EXPERIMENT_WHY = (
    "Recursive 512-token chunks with 64 overlap, a strong small local embedder (bge-small), "
    "and exact cosine at top-10 make a solid, cost-free starting point that works well on "
    "most corpora. Change one axis at a time from here."
)
