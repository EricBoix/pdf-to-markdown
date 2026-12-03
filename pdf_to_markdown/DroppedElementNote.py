from dataclasses import dataclass

from .PageLayout import PageLayout


@dataclass(frozen=True)
class DroppedElementNote:
    """The note that an element dropped from the document (e.g. a blockquote
    repeating a paragraph) leaves in the markdown, where it stood: just before the
    element that followed it or, when it ended its level, just after the element
    that preceded it (see PageBreakInserter). The note is written when the page
    markers are, and tells the page the element was on."""

    page_layout: PageLayout
    note: str
    # The element that followed the dropped one, None when it ended its level
    before: object | None
    # The element that preceded it, None when it opened its level
    after: object | None
