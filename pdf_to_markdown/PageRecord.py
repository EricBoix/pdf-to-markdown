from dataclasses import dataclass
from enum import Enum

from .PageLayout import PageLayout


class PageRecordKind(Enum):
    """What a page record tells."""

    # A page that the converter left out of the text: it has no element in the
    # document, its note stands, in the place of a page marker, before the first
    # element that is on a later page
    LEFT_OUT_PAGE = "left out page"
    # What was dropped from a page that stays in the document (a running header,
    # a rotated text): its note stands right after the marker of its page, or,
    # when no element starts on that page, before the marker of the next one
    PAGE_NOTE = "page note"
    # An element dropped from the document, which stood on a page that still has
    # elements: its note stands where the element stood, just before the element
    # that followed it or, when it ended its level, just after the one that
    # preceded it. Unlike a left out page it does not take the place of a marker
    DROPPED_ELEMENT = "dropped element"


@dataclass(frozen=True)
class PageRecord:
    """What the converter has to say about a page that has no sentence to say it
    with: a page it left out, what it dropped from a page, an element it dropped
    (see PageRecordKind).

    The page records are the page level information of a document, next to its
    sentences, which carry the page they stand on. They are written in the
    markdown when the page markers are (see Document.to_markdown): the page break
    leaves of the document (see PageBreakInserter, which puts them) hold the
    marker of a page or the note of a record, in reading order. Each tells the page
    it is about (see ConverterNote for how a note reads).
    """

    kind: PageRecordKind
    page_layout: PageLayout
    # What the converter did, the first part of the note ("running header
    # dropped: '287 THE VIPASSANA JHANAS'", "page dropped")
    note: str
    # For a dropped element only: the element that followed the dropped one, None
    # when it ended its level
    before: object | None = None
    # For a dropped element only: the element that preceded it, None when it
    # opened its level
    after: object | None = None

    @classmethod
    def left_out_page(cls, page_layout: PageLayout, note: str) -> "PageRecord":
        return cls(PageRecordKind.LEFT_OUT_PAGE, page_layout, note)

    @classmethod
    def page_note(cls, page_layout: PageLayout, note: str) -> "PageRecord":
        return cls(PageRecordKind.PAGE_NOTE, page_layout, note)

    @classmethod
    def dropped_element(
        cls,
        page_layout: PageLayout,
        note: str,
        before: object | None,
        after: object | None,
    ) -> "PageRecord":
        return cls(PageRecordKind.DROPPED_ELEMENT, page_layout, note, before, after)
