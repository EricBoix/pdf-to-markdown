from dataclasses import dataclass

from .PageLayout import PageLayout
from .PageMarker import PageMarker


@dataclass(frozen=True)
class PageComment:
    """A comment of the markdown that tells where the document goes on to another
    page of the original document: the marker of the page that starts there
    (see PageMarker), or, for what the converter left out of the text, the note
    that tells what it did (see PageRecord, ConverterNote).

    It is no element of the document: it is not numbered and it holds no text.
    It stands in a PagePlan, between the elements."""

    page_layout: PageLayout
    # For a page that the converter left out of the text (see the rule
    # IllustrationRepeatingBodyIsDropped), or what it dropped: what it did, in
    # place of the marker of the page (see PagePlacer)
    note: str | None = None

    @property
    def comment(self) -> str:
        """The page marker, as an html comment (the converter note when the page
        was left out of the text)."""
        marker = PageMarker.from_layout(self.page_layout)
        if self.note is not None:
            return marker.to_note_comment(self.note)
        return marker.to_comment()


class PagePlan:
    """Where the comments of the pages stand among the elements of a document
    (see PagePlacer, which makes it, and MarkdownWriter, which reads it).

    A container (a level of the document, or a paragraph) holds elements: the
    sublevels of a level, the sentences of a paragraph. The comments stand in the
    slots between them: the slot of index 0 is before the first element, the one
    of index n (the number of elements) after the last one.

    The document itself is untouched: it holds elements only, the plan is kept
    next to it (see DocumentHierarchicalRoot.page_plan).
    """

    def __init__(self) -> None:
        self._slots: dict[object, dict[int, list[PageComment]]] = {}

    def add(self, container: object, index: int, comment: PageComment) -> None:
        """Put the comment in the slot of the container, after those already
        there."""
        self._slots.setdefault(container, {}).setdefault(index, []).append(comment)

    def before(self, container: object, index: int) -> list[PageComment]:
        """The comments of the slot, in reading order (none for a slot that holds
        none, or for a container that the plan knows nothing of)."""
        return list(self._slots.get(container, {}).get(index, []))
