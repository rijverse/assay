"""Serve the built frontend so the whole thing stays one process and one command.

The Vite build drops hashed assets and an index.html into assay/web/static. We serve any real
file directly and fall back to index.html for client-side routes, while leaving /api alone.

You can override the static root with $ASSAY_STATIC_DIR. That is handy for tests, which do not
build the frontend, and for pointing at a dev build.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

PACKAGE_STATIC_DIR = Path(__file__).resolve().parent.parent / "web" / "static"


def static_dir() -> Path:
    override = os.environ.get("ASSAY_STATIC_DIR")
    return Path(override).resolve() if override else PACKAGE_STATIC_DIR


def mount_frontend(app: FastAPI) -> None:
    base = static_dir()
    index = base / "index.html"

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str) -> FileResponse:
        # Never let the SPA fallback swallow unmatched API routes.
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="not found")
        candidate = (base / full_path).resolve()
        if full_path and base in candidate.parents and candidate.is_file():
            return FileResponse(candidate)
        if index.is_file():
            return FileResponse(index)
        raise HTTPException(status_code=404, detail="frontend not built")
