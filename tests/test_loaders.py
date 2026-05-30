"""Loaders must emit text with stable, correct character offsets."""

from __future__ import annotations

import pytest

from assay.core.config import LoaderConfig
from assay.core.loaders import (
    UnsupportedFileError,
    loader_for_extension,
    resolve_loader,
)


def test_text_loader_keeps_text_verbatim(tmp_path):
    content = "Hello world.\nSecond line.\n"
    f = tmp_path / "doc.txt"
    f.write_text(content, encoding="utf-8")

    loader = resolve_loader(LoaderConfig(name="auto"), str(f))
    doc = loader.load(str(f))

    assert doc.text == content
    assert doc.num_chars == len(content)
    assert doc.structure.headings == []


def test_markdown_loader_records_heading_offsets(tmp_path):
    content = "# Title\n\nSome intro text.\n\n## A Section\n\nmore text\n"
    f = tmp_path / "doc.md"
    f.write_text(content, encoding="utf-8")

    loader = resolve_loader(LoaderConfig(name="auto"), str(f))
    doc = loader.load(str(f))

    # Text is unchanged so offsets map exactly back to the source.
    assert doc.text == content
    titles = [(h.level, h.text) for h in doc.structure.headings]
    assert titles == [(1, "Title"), (2, "A Section")]

    # Every recorded span actually points at its heading line in the text.
    for h in doc.structure.headings:
        snippet = doc.text[h.start_char : h.end_char]
        assert snippet.lstrip().startswith("#")
        assert h.text in snippet


def test_resolve_loader_auto_dispatches_on_extension(tmp_path):
    f = tmp_path / "notes.markdown"
    f.write_text("# Hi\n", encoding="utf-8")
    loader = resolve_loader(LoaderConfig(name="auto"), str(f))
    assert loader.name == "markdown"


def test_resolve_loader_explicit_name(tmp_path):
    f = tmp_path / "weird.dat"
    f.write_text("plain", encoding="utf-8")
    loader = resolve_loader(LoaderConfig(name="text"), str(f))
    doc = loader.load(str(f))
    assert doc.text == "plain"


def test_unsupported_extension_raises(tmp_path):
    f = tmp_path / "image.png"
    f.write_bytes(b"\x89PNG")
    with pytest.raises(UnsupportedFileError):
        resolve_loader(LoaderConfig(name="auto"), str(f))


def test_loader_for_extension():
    assert loader_for_extension("a.txt") == "text"
    assert loader_for_extension("README.MD") == "markdown"
    assert loader_for_extension("x.unknown") is None
