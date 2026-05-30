"""Capability discovery: which loaders, chunkers, embedders and retrievers exist, and the
default experiment we recommend.

The frontend uses these to build config forms from each plugin's JSON Schema, and to pre-fill
the default experiment along with its one-line rationale.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from assay.api.schemas import PluginInfo
from assay.core.config import DEFAULT_EXPERIMENT_WHY, ExperimentConfig
from assay.core.registry import Registry, chunkers, embedders, loaders, retrievers

router = APIRouter(tags=["meta"])


def _plugins(registry: Registry[Any]) -> list[PluginInfo]:
    return [
        PluginInfo(
            name=spec.name,
            description=spec.description,
            capabilities=spec.capabilities,
            config_schema=spec.json_schema(),
        )
        for spec in registry
    ]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/parsers", response_model=list[PluginInfo])
def list_parsers() -> list[PluginInfo]:
    return _plugins(loaders)


@router.get("/chunkers", response_model=list[PluginInfo])
def list_chunkers() -> list[PluginInfo]:
    return _plugins(chunkers)


@router.get("/embedders", response_model=list[PluginInfo])
def list_embedders() -> list[PluginInfo]:
    return _plugins(embedders)


@router.get("/retrievers", response_model=list[PluginInfo])
def list_retrievers() -> list[PluginInfo]:
    return _plugins(retrievers)


@router.get("/default-experiment")
def default_experiment() -> dict[str, Any]:
    """The default config we pre-fill in the UI, together with the reason behind it."""
    return {
        "config": ExperimentConfig().model_dump(),
        "why": DEFAULT_EXPERIMENT_WHY,
    }
