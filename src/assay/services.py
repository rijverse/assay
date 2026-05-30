"""Application services. This is the thin layer that both the API and the CLI call into.

These functions tie together the engine (the loaders), the blob store and the SQLite
metadata. Keeping them here instead of in the routers means the headless CLI can reach the
same logic without going through HTTP.
"""

from __future__ import annotations

import dataclasses
import mimetypes
import tempfile
from pathlib import Path

from sqlmodel import Session, col, select

from assay.core.config import LoaderConfig
from assay.core.loaders import UnsupportedFileError, resolve_loader
from assay.store.blobs import store_text
from assay.store.db import Document, Project


class ServiceError(Exception):
    """A user-facing service error (maps to a 4xx at the API boundary)."""


def create_project(session: Session, name: str) -> Project:
    name = name.strip()
    if not name:
        raise ServiceError("project name must not be empty")
    project = Project(name=name)
    session.add(project)
    session.commit()
    session.refresh(project)
    return project


def list_projects(session: Session) -> list[Project]:
    return list(session.exec(select(Project).order_by(col(Project.created_at))).all())


def get_project(session: Session, project_id: str) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise ServiceError(f"project {project_id!r} not found")
    return project


def import_document(
    session: Session,
    project_id: str,
    filename: str,
    data: bytes,
) -> Document:
    """Parse an uploaded file into a Document row and a content-addressed text blob."""
    project = session.get(Project, project_id)
    if project is None:
        raise ServiceError(f"project {project_id!r} not found")

    # Loaders work on file paths, so stage the upload to a temp file with the right suffix.
    # That lets extension-based loader resolution work.
    suffix = Path(filename).suffix
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        tmp.write(data)
        tmp.flush()
        try:
            loader = resolve_loader(LoaderConfig(name="auto"), filename)
        except UnsupportedFileError as exc:
            raise ServiceError(str(exc)) from exc
        parsed = loader.load(tmp.name)

    content_hash = store_text(parsed.text)
    mime, _ = mimetypes.guess_type(filename)

    document = Document(
        project_id=project_id,
        filename=filename,
        content_hash=content_hash,
        mime=mime or "text/plain",
        parser=loader.name,
        parser_version="1",
        num_chars=len(parsed.text),
        structure_json=dataclasses.asdict(parsed.structure),
    )
    session.add(document)
    session.commit()
    session.refresh(document)
    return document


def list_documents(session: Session, project_id: str) -> list[Document]:
    return list(
        session.exec(
            select(Document)
            .where(col(Document.project_id) == project_id)
            .order_by(col(Document.created_at))
        ).all()
    )


def get_document(session: Session, document_id: str) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise ServiceError(f"document {document_id!r} not found")
    return document
