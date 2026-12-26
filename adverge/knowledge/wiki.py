"""Wiki pages (Part 120).

A wiki page is a title, a body, and the citations that support it. Rendering is
deterministic markdown; a page with no citations is marked `uncited` rather than
being presented as sourced.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Page:
    slug: str
    title: str
    body: str
    citations: List[str] = field(default_factory=list)
    updated_at: str = ""

    def __post_init__(self) -> None:
        if not self.slug.replace("-", "").replace("_", "").isalnum():
            raise ValueError("slug must be alphanumeric with - or _: %r" % self.slug)
        if not self.title.strip():
            raise ValueError("title is required")
        if not self.body.strip():
            raise ValueError("body is required")

    @property
    def cited(self) -> bool:
        return bool(self.citations)

    def as_dict(self) -> Dict[str, Any]:
        return {"slug": self.slug, "title": self.title, "body": self.body,
                "citations": list(self.citations), "cited": self.cited,
                "updated_at": self.updated_at}


def render(page: Page) -> str:
    parts = ["# %s" % page.title, "", page.body.strip(), ""]
    if page.citations:
        parts += ["## Sources", ""] + ["- %s" % item for item in page.citations]
    else:
        parts += ["> uncited: this page has no recorded source"]
    return "\n".join(parts).rstrip() + "\n"


def index(pages: List[Page]) -> Dict[str, Any]:
    return {"pages": len(pages),
            "cited": sum(1 for page in pages if page.cited),
            "uncited": [page.slug for page in pages if not page.cited],
            "slugs": sorted(page.slug for page in pages)}
