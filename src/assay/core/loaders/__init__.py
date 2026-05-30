"""Loader registration and lookup.

Importing this package registers the built-in loaders. resolve_loader picks one, either by an
explicit name or, when name is "auto", by the file extension.
"""

from __future__ import annotations

from pathlib import Path

from assay.core.config import LoaderConfig
from assay.core.loaders.base import Loader
from assay.core.loaders.text import MarkdownLoader, TextLoader
from assay.core.registry import loaders

loaders.register(
    TextLoader.name,
    TextLoader,
    LoaderConfig,
    description="Plain text, kept exactly as is.",
    capabilities={"extensions": list(TextLoader.extensions)},
)
loaders.register(
    MarkdownLoader.name,
    MarkdownLoader,
    LoaderConfig,
    description="Markdown kept as is, with ATX headings recorded as structure.",
    capabilities={"extensions": list(MarkdownLoader.extensions)},
)


_BY_EXTENSION: dict[str, str] = {}
for spec in loaders:
    for ext in spec.capabilities.get("extensions", []):
        _BY_EXTENSION[ext] = spec.name


class UnsupportedFileError(ValueError):
    """Raised when no registered loader can handle a file."""


def loader_for_extension(filename: str) -> str | None:
    """Return the loader name registered for this filename's extension, or None."""
    return _BY_EXTENSION.get(Path(filename).suffix.lower())


def resolve_loader(config: LoaderConfig, filename: str) -> Loader:
    """Build the loader that config selects for this filename.

    When config.name is "auto" we dispatch on the file extension.
    """
    name = config.name
    if name == "auto":
        resolved = loader_for_extension(filename)
        if resolved is None:
            raise UnsupportedFileError(
                f"no loader for {Path(filename).suffix!r} (file: {filename!r})"
            )
        name = resolved
    spec = loaders.get(name)
    loader: Loader = spec.cls()
    return loader


__all__ = [
    "Loader",
    "MarkdownLoader",
    "TextLoader",
    "UnsupportedFileError",
    "loader_for_extension",
    "resolve_loader",
]
