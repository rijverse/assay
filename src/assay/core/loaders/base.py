"""The Loader protocol.

A loader turns a source file into a Document with canonical text and structure. The whole
span-anchoring and eval story rests on loaders producing text with stable character offsets.
So a loader has to keep Document.text lined up, byte for byte, with the offsets it records in
Document.structure.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from assay.core.types import Document


@runtime_checkable
class Loader(Protocol):
    """Parse a single file into a Document."""

    name: str
    extensions: tuple[str, ...]

    def load(self, path: str) -> Document: ...
