"""Loads the offline fixture corpus: Markdown files with `url` and `title` front matter."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from researchkit.core.schemas import Page


@lru_cache(maxsize=8)
def load_corpus(path: str) -> dict[str, Page]:
    root = Path(path)
    if not root.is_dir():
        raise FileNotFoundError(f"Fixture corpus not found: {root.resolve()}")
    pages: dict[str, Page] = {}
    for file in sorted(root.glob("*.md")):
        raw = file.read_text(encoding="utf-8")
        if not raw.startswith("---"):
            raise ValueError(f"{file} has no front matter")
        _, front, body = raw.split("---", 2)
        meta = yaml.safe_load(front) or {}
        if "url" not in meta:
            raise ValueError(f"{file} front matter has no url")
        pages[meta["url"]] = Page(
            url=meta["url"], title=meta.get("title", file.stem), text=body.strip()
        )
    return pages
