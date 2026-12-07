import logging
import re
from dataclasses import dataclass
from enum import Enum

from .ImplicitListDeclaration import ImplicitListDeclaration


class ImplicitListRole(Enum):
    """The role of a paragraph with respect to the implicit lists."""

    NONE = "none"
    # The paragraph is an item of a list that the original document sets with
    # no list marker of markdown (see ImplicitListAnnotator).
    ITEM = "item"


@dataclass(frozen=True)
class ImplicitListPlacement:
    """The role of a paragraph, and what it needs to be written as an item of a
    markdown list."""

    role: ImplicitListRole = ImplicitListRole.NONE
    # 0 for an item of the outermost list
    depth: int = 0
    # The item follows another item (of the same list, or of the list that it
    # is nested in): no blank line between the two (a tight list).
    tight: bool = False
    # The marker written before the text of an item that has none (a list
    # declared by the book), empty for an item that bears its own marker.
    added_marker: str = ""
    # The column where the text of the item starts, the one that the lines
    # following a page marker, within the item, must be indented at.
    content_indentation: int = 0
    # The column of an html comment (e.g. a PageMarker) standing between this
    # item and the previous one: it belongs to the previous item, otherwise it
    # would end the list.
    comment_indentation: int = 0


class ImplicitListAnnotator:
    """Detects the lists of a level that the original document sets without
    the markers of markdown, to write them as tight markdown lists.

    HEURISTIC. A paragraph is an item when:
    - it starts with one of the marker patterns of the book (e.g. "- " that a
      bullet is folded to, or "1) "), or
    - it lies within the span of a list that the book declares (see
      ImplicitListDeclaration).
    Assumption: a paragraph that starts with a marker of the book is an item,
    whatever the item that precedes it. Failure mode: a paragraph that merely
    starts with a hyphen (a bullet and a hyphen are folded to the same
    character) is written as an item. Disable: a book that declares neither
    markers nor lists.

    The page breaks are transparent: a list goes on across them (the paragraphs
    that follow one another in the level, whatever the page they are on, are
    the ones this class is told about).
    """

    _logger = logging.getLogger("pdf_to_markdown")

    # What is written before the text of an item that has no marker
    ADDED_MARKER = "- "
    # How much the content of an item is indented in the list that encloses it
    INDENTATION_PER_DEPTH = 2

    def __init__(
        self,
        declarations: "tuple[ImplicitListDeclaration, ...] | list" = (),
        marker_patterns: "tuple[str, ...] | list" = (),
    ) -> None:
        self.declarations = list(declarations)
        self._markers = [re.compile(pattern) for pattern in marker_patterns]

    def heuristic_annotate(
        self, entries: "list[tuple[str, int] | None]"
    ) -> list[ImplicitListPlacement]:
        """Return the placement of each sibling of a level.

        An entry is the (text, page number) of a paragraph; None stands for a
        sibling that is not a paragraph (a table, a sub-chapter): such a
        sibling ends any list.
        """
        spans = self._find_spans(entries)
        placements = [ImplicitListPlacement()] * len(entries)
        previous_item: ImplicitListPlacement | None = None
        for index, entry in enumerate(entries):
            if entry is None:
                previous_item = None
                continue
            text, _page_number = entry
            enclosing_lists = sum(1 for start, end in spans if start <= index <= end)
            marker_width = self._marker_width(text)
            if enclosing_lists:
                depth = enclosing_lists - 1
                added_marker = "" if marker_width else self.ADDED_MARKER
                content_width = marker_width or len(self.ADDED_MARKER)
            elif marker_width:
                depth = 0
                added_marker = ""
                content_width = marker_width
            else:
                previous_item = None
                continue
            placement = ImplicitListPlacement(
                ImplicitListRole.ITEM,
                depth=depth,
                tight=previous_item is not None,
                added_marker=added_marker,
                content_indentation=depth * self.INDENTATION_PER_DEPTH + content_width,
                comment_indentation=(
                    previous_item.content_indentation if previous_item else 0
                ),
            )
            placements[index] = placement
            previous_item = placement
        return placements

    def starts_an_item(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that starts a page is the first line of an item,
        and thus no continuation of the paragraph above it.

        The paragraph is one when it starts with a marker, when it is the first
        item of a declared list, or when it is on a page that a declared list
        goes over (it then starts with a capital: an item that a page break cuts
        goes on with a lowercase letter).
        """
        if self._marker_width(text):
            return True
        for declaration in self.declarations:
            if page_number == declaration.start_page_number:
                if text.startswith(declaration.start_text):
                    return True
            elif (
                declaration.start_page_number < page_number
                and page_number <= declaration.end_page_number
                and not text[:1].islower()
            ):
                return True
        return False

    def ends_a_list(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that ends a page is the last item of a declared
        list: what starts the next page does not continue it (unless it goes on
        with a lowercase letter, as an item that the page break cuts)."""
        return any(
            page_number == declaration.end_page_number
            and text.startswith(declaration.end_text)
            for declaration in self.declarations
        )

    def _marker_width(self, text: str) -> int:
        """The width of the marker that starts a text, 0 when it has none."""
        for marker in self._markers:
            match = marker.match(text)
            if match:
                return match.end()
        return 0

    def _find_spans(
        self, entries: "list[tuple[str, int] | None]"
    ) -> list[tuple[int, int]]:
        """The (first index, last index) of each declared list found among the
        siblings of the level. A list that starts elsewhere is not looked for
        here; one that starts here and ends nowhere is reported."""
        spans = []
        for declaration in self.declarations:
            start = self._find_item(
                entries, 0, declaration.start_page_number, declaration.start_text
            )
            if start is None:
                continue
            end = self._find_item(
                entries, start, declaration.end_page_number, declaration.end_text
            )
            if end is None:
                self._logger.warning(
                    f"The last item of the implicit list {declaration.name!r} "
                    f"({declaration.end_text!r}, page {declaration.end_page_number}) "
                    "is not found: the list is left as paragraphs."
                )
                continue
            spans.append((start, end))
        return spans

    @staticmethod
    def _find_item(
        entries: "list[tuple[str, int] | None]",
        first_index: int,
        page_number: int,
        text_beginning: str,
    ) -> int | None:
        for index in range(first_index, len(entries)):
            entry = entries[index]
            if entry is None:
                continue
            text, entry_page_number = entry
            if entry_page_number == page_number and text.startswith(text_beginning):
                return index
        return None
