"""Content-addressed storage for parsed document text.

The text itself does not live in SQLite. Only its content_hash does. We write the text once
to <data>/blobs/<sha256>.txt and share it across any Document with the same content. So
re-importing the same file does no work, and editing a file gives it a new hash. Old runs
stay reproducible against the text they were built on.
"""

from __future__ import annotations

import hashlib

from assay.paths import blobs_dir


def content_hash(text: str) -> str:
    """SHA-256 of the utf-8 text. This is the blob's address."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def store_text(text: str) -> str:
    """Write text to the blob store if it is not there yet and return its content hash."""
    digest = content_hash(text)
    path = blobs_dir() / f"{digest}.txt"
    if not path.exists():
        # Write atomically so a crashed/concurrent writer can't leave a partial blob.
        tmp = path.with_suffix(".txt.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    return digest


def load_text(digest: str) -> str:
    """Read the text stored under this digest."""
    return (blobs_dir() / f"{digest}.txt").read_text(encoding="utf-8")


def has_blob(digest: str) -> bool:
    return (blobs_dir() / f"{digest}.txt").exists()
