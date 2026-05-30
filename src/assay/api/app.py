"""Builds the FastAPI application.

The app is a thin layer over the services and the engine. It wires up the routers, sets up
the SQLite schema, and serves the built frontend. We import assay.core.loaders here so the
built-in plugins are registered before the meta endpoints try to list them.
"""

from __future__ import annotations

from fastapi import FastAPI

import assay.core.loaders  # noqa: F401  (imported so the built-in loaders register)
from assay import __version__
from assay.api.routers import documents, meta, projects
from assay.api.static import mount_frontend
from assay.store.db import init_db


def create_app() -> FastAPI:
    app = FastAPI(title="Assay", version=__version__)

    init_db()

    app.include_router(meta.router, prefix="/api")
    app.include_router(projects.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")

    # Static frontend is mounted last so its catch-all never shadows the API.
    mount_frontend(app)
    return app
