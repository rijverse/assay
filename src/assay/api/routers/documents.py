"""Importing documents and reading them back.

Upload parses a file into a Document, which is a text blob plus its structure. The text
endpoint hands back the canonical extracted text so the frontend can highlight spans on it.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session

from assay import services
from assay.api.schemas import DocumentRead, DocumentText
from assay.services import ServiceError
from assay.store.blobs import load_text
from assay.store.db import get_session

router = APIRouter(tags=["documents"])


@router.post(
    "/projects/{project_id}/documents",
    response_model=DocumentRead,
    status_code=201,
)
async def upload_document(
    project_id: str,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> DocumentRead:
    data = await file.read()
    filename = file.filename or "upload"
    try:
        document = services.import_document(session, project_id, filename, data)
    except ServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DocumentRead.of(document)


@router.get("/projects/{project_id}/documents", response_model=list[DocumentRead])
def list_documents(project_id: str, session: Session = Depends(get_session)) -> list[DocumentRead]:
    return [DocumentRead.of(d) for d in services.list_documents(session, project_id)]


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(document_id: str, session: Session = Depends(get_session)) -> DocumentRead:
    try:
        document = services.get_document(session, document_id)
    except ServiceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return DocumentRead.of(document)


@router.get("/documents/{document_id}/text", response_model=DocumentText)
def get_document_text(document_id: str, session: Session = Depends(get_session)) -> DocumentText:
    try:
        document = services.get_document(session, document_id)
    except ServiceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return DocumentText(id=document.id, text=load_text(document.content_hash))
