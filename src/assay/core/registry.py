"""Registries that map a name to a plugin.

Everything pluggable in Assay (loaders, chunkers, embedders, retrievers and so on) is found
through a registry. That way the API and UI can list the available options, along with their
config schemas, without importing the implementation modules.

Each plugin is described by a PluginSpec: a stable name, the implementation class, and the
Pydantic config model that holds its knobs. The /api/parsers endpoint and its siblings turn
those specs into JSON Schema for the frontend.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


@dataclass(frozen=True)
class PluginSpec(Generic[T]):
    """A registered plugin: its name, implementation class, and config schema."""

    name: str
    cls: type[T]
    config_cls: type[BaseModel]
    description: str = ""
    capabilities: dict[str, Any] = field(default_factory=dict)

    def json_schema(self) -> dict[str, Any]:
        """JSON Schema for this plugin's config, for the UI to render a form."""
        return self.config_cls.model_json_schema()


class Registry(Generic[T]):
    """A name → :class:`PluginSpec` map for one plugin kind (e.g. ``"loader"``)."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self._specs: dict[str, PluginSpec[T]] = {}

    def register(
        self,
        name: str,
        cls: type[T],
        config_cls: type[BaseModel],
        *,
        description: str = "",
        capabilities: dict[str, Any] | None = None,
    ) -> type[T]:
        """Register an implementation. Returns cls unchanged, which is handy when registering."""
        if name in self._specs:
            raise ValueError(f"{self.kind} {name!r} is already registered")
        self._specs[name] = PluginSpec(
            name=name,
            cls=cls,
            config_cls=config_cls,
            description=description,
            capabilities=capabilities or {},
        )
        return cls

    def get(self, name: str) -> PluginSpec[T]:
        try:
            return self._specs[name]
        except KeyError:
            raise KeyError(
                f"unknown {self.kind} {name!r}. available: {sorted(self._specs)}"
            ) from None

    def names(self) -> list[str]:
        return sorted(self._specs)

    def specs(self) -> list[PluginSpec[T]]:
        return [self._specs[n] for n in self.names()]

    def __contains__(self, name: object) -> bool:
        return name in self._specs

    def __iter__(self) -> Iterator[PluginSpec[T]]:
        return iter(self.specs())

    def __len__(self) -> int:
        return len(self._specs)


# The four core registries. Implementations register into these at import time.
# Chunkers, embedders and retrievers get filled in during later milestones. The registries
# already exist so the plugin architecture and its API surface are in place for M0.
loaders: Registry[Any] = Registry("loader")
chunkers: Registry[Any] = Registry("chunker")
embedders: Registry[Any] = Registry("embedder")
retrievers: Registry[Any] = Registry("retriever")
