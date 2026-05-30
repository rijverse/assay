"""Where Assay keeps its data on disk.

Everything we persist (the SQLite metadata DB, the text blobs, and later on the
parse/chunk/embedding caches) goes under one directory. That keeps the tool local and makes
it trivial to back up or wipe.

We look for the location in this order:

1. $ASSAY_DATA_DIR if it is set. Tests use this to point at a temp dir.
2. Otherwise ~/.assay.
"""

from __future__ import annotations

import os
from pathlib import Path

_ENV_VAR = "ASSAY_DATA_DIR"


def data_dir() -> Path:
    """Return the Assay data directory, creating it if necessary."""
    root = os.environ.get(_ENV_VAR)
    path = Path(root).expanduser() if root else Path.home() / ".assay"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    """Path to the SQLite metadata database."""
    return data_dir() / "assay.db"


def blobs_dir() -> Path:
    """Directory holding content-addressed parsed-text blobs."""
    path = data_dir() / "blobs"
    path.mkdir(parents=True, exist_ok=True)
    return path
