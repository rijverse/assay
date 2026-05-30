"""Shared fixtures.

Every test runs against a fresh, isolated data directory (its own SQLite DB + blob store) by
pointing ``ASSAY_DATA_DIR`` at a temp dir. The engine is keyed by DB URL, so a unique temp dir
per test means no shared state.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

import assay.core.loaders  # noqa: F401  (registers built-in loaders for all tests)


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path, monkeypatch) -> Iterator[None]:
    monkeypatch.setenv("ASSAY_DATA_DIR", str(tmp_path / "data"))
    # Serve a minimal index.html from a temp static dir so the SPA-serving tests don't
    # depend on the (gitignored) built frontend being present.
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text(
        "<!doctype html><title>Assay</title><div id='root'></div>", encoding="utf-8"
    )
    monkeypatch.setenv("ASSAY_STATIC_DIR", str(static))
    yield


@pytest.fixture
def client(isolated_data_dir: None) -> TestClient:
    from assay.api.app import create_app

    return TestClient(create_app())
