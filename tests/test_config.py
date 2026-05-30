"""ExperimentConfig and the chunker discriminated union."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from assay.core.config import (
    ExperimentConfig,
    FixedChunkerConfig,
    MarkdownChunkerConfig,
    RecursiveChunkerConfig,
    SentenceChunkerConfig,
)


def test_default_experiment_is_the_validated_baseline():
    cfg = ExperimentConfig()
    assert isinstance(cfg.chunker, RecursiveChunkerConfig)
    assert cfg.chunker.chunk_tokens == 512
    assert cfg.chunker.overlap_tokens == 64
    assert cfg.embedder.name == "fastembed"
    assert cfg.retriever.mode == "exact"
    assert cfg.retriever.top_k == 10
    assert cfg.reranker is None


@pytest.mark.parametrize(
    ("name", "cls"),
    [
        ("fixed", FixedChunkerConfig),
        ("recursive", RecursiveChunkerConfig),
        ("sentence", SentenceChunkerConfig),
        ("markdown", MarkdownChunkerConfig),
    ],
)
def test_chunker_discriminated_union_selects_right_class(name, cls):
    cfg = ExperimentConfig.model_validate({"chunker": {"name": name}})
    assert isinstance(cfg.chunker, cls)


def test_chunker_config_round_trips_through_json():
    cfg = ExperimentConfig.model_validate(
        {"chunker": {"name": "fixed", "chunk_tokens": 256, "overlap_tokens": 16}}
    )
    restored = ExperimentConfig.model_validate(cfg.model_dump())
    assert isinstance(restored.chunker, FixedChunkerConfig)
    assert restored.chunker.chunk_tokens == 256
    assert restored.chunker.overlap_tokens == 16


def test_unknown_chunker_name_is_rejected():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate({"chunker": {"name": "nope"}})


def test_negative_chunk_size_is_rejected():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate({"chunker": {"name": "fixed", "chunk_tokens": 0}})


def test_embedder_allows_provider_specific_extra_fields():
    cfg = ExperimentConfig.model_validate(
        {"embedder": {"name": "openai", "model": "text-embedding-3-small", "dimensions": 256}}
    )
    assert cfg.embedder.name == "openai"
    assert cfg.embedder.model_dump()["dimensions"] == 256
