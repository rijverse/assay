"""Simple text loaders: plain text and Markdown.

Both keep the file contents exactly as they are and use that as the canonical text, so the
character offsets line up with the bytes the user can actually see. That is what makes span
highlighting trustworthy. The Markdown loader also records ATX headings (# through ######) in
the document structure, again without touching the text.
"""

from __future__ import annotations

import re
from pathlib import Path

from assay.core.types import DocStructure, Document, Heading


def _read(path: str) -> str:
    # Read as utf-8 but replace bad bytes instead of raising, so one stray byte never crashes
    # an import. The offsets stay valid because we never re-encode the text after this.
    return Path(path).read_text(encoding="utf-8", errors="replace")


class TextLoader:
    """Load a .txt file as is."""

    name = "text"
    extensions = (".txt", ".text")

    def load(self, path: str) -> Document:
        text = _read(path)
        return Document(text=text, structure=DocStructure())


_ATX_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*#*[ \t]*$", re.MULTILINE)


class MarkdownLoader:
    """Load a .md file as is and record its ATX headings as structure."""

    name = "markdown"
    extensions = (".md", ".markdown")

    def load(self, path: str) -> Document:
        text = _read(path)
        headings: list[Heading] = []
        for m in _ATX_HEADING.finditer(text):
            level = len(m.group(1))
            title = m.group(2).strip()
            if title:
                headings.append(
                    Heading(
                        level=level,
                        text=title,
                        start_char=m.start(),
                        end_char=m.end(),
                    )
                )
        return Document(text=text, structure=DocStructure(headings=headings))
