"""Request and response shapes for the API.

We keep these separate from the SQLModel tables so the wire format is explicit and stable.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from assay.store.db import Document, Project


class ProjectCreate(BaseModel):
    name: str


class ProjectRead(BaseModel):
    id: str
    name: str
    created_at: datetime

    @classmethod
    def of(cls, p: Project) -> ProjectRead:
        return cls(id=p.id, name=p.name, created_at=p.created_at)


class DocumentRead(BaseModel):
    id: str
    project_id: str
    filename: str
    content_hash: str
    mime: str
    parser: str
    parser_version: str
    num_chars: int
    structure: dict[str, Any]
    created_at: datetime

    @classmethod
    def of(cls, d: Document) -> DocumentRead:
        return cls(
            id=d.id,
            project_id=d.project_id,
            filename=d.filename,
            content_hash=d.content_hash,
            mime=d.mime,
            parser=d.parser,
            parser_version=d.parser_version,
            num_chars=d.num_chars,
            structure=d.structure_json,
            created_at=d.created_at,
        )


class DocumentText(BaseModel):
    id: str
    text: str


class PluginInfo(BaseModel):
    """A registered plugin together with the JSON Schema for its config."""

    name: str
    description: str
    capabilities: dict[str, Any]
    config_schema: dict[str, Any]
