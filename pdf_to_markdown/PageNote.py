from dataclasses import dataclass


@dataclass(frozen=True)
class PageNote:
    """What the converter dropped from a page, as the note that stands on that
    page in the markdown, right after its page marker (see PageBreakInserter): the
    running header that the rule RunningHeaderIsRemovedByPattern removed, the
    rotated text that the extraction does not read.

    The text of the page is final long before the document is built, so the note
    is kept apart: the note is written when the page markers are, and tells the
    page it stands on (see ConverterNote)."""

    # The index of the page, as TextExtractor numbers the pages
    page_number: int
    # What the converter did, as the first part of the note ("running header
    # dropped: '287 THE VIPASSANA JHANAS'")
    what: str
