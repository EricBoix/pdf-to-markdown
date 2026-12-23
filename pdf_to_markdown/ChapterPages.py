from dataclasses import dataclass

from .ExtractedPage import ExtractedPage
from .PageLayout import PageLayout


@dataclass(frozen=True)
class ChapterPages:
    """A top level chapter as DocumentBreaker finds it, before its text is broken:
    its name, how the book calls its level, the page that opens it, and the
    original pages that constitute it, in order (see
    DocumentBlockBreaker.break_chapters, which breaks them into blocks)."""

    name: str
    label: str
    page_layout: PageLayout
    pages: tuple[ExtractedPage, ...]
