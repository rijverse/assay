"""Project CRUD."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from assay import services
from assay.api.schemas import ProjectCreate, ProjectRead
from assay.services import ServiceError
from assay.store.db import get_session

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectRead, status_code=201)
def create_project(body: ProjectCreate, session: Session = Depends(get_session)) -> ProjectRead:
    try:
        project = services.create_project(session, body.name)
    except ServiceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ProjectRead.of(project)


@router.get("", response_model=list[ProjectRead])
def list_projects(session: Session = Depends(get_session)) -> list[ProjectRead]:
    return [ProjectRead.of(p) for p in services.list_projects(session)]


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: str, session: Session = Depends(get_session)) -> ProjectRead:
    try:
        project = services.get_project(session, project_id)
    except ServiceError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ProjectRead.of(project)
