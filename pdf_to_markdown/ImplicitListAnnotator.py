import logging
import re
from dataclasses import dataclass
from enum import Enum

from .FontBlockFinder import FontBlockFinder
from .ImplicitListDeclaration import ImplicitListDeclaration
from .PageFontRegistry import PageFontRegistry


class ImplicitListRole(Enum):
    """The role of a paragraph with respect to the implicit lists."""

    NONE = "none"
    # The paragraph is an item of a list that the original document sets with
    # no list marker of markdown (see ImplicitListAnnotator).
    ITEM = "item"
    # The paragraph goes on with the item above it: a line of the item that the
    # original document indents (a hanging indent) was cut as a paragraph.
    CONTINUATION = "continuation"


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


@dataclass(frozen=True)
class ImplicitListSpan:
    """The paragraphs of a level that make a list: from the index of the first
    to the index of the last (both included), with what tells the items among
    them (see ImplicitListDeclaration)."""

    first_index: int
    last_index: int
    item_start_texts: tuple[str, ...] = ()
    item_start_fonts: tuple[str, ...] = ()

    def holds(self, index: int) -> bool:
        return self.first_index <= index <= self.last_index


class ImplicitListAnnotator:
    """Detects the lists of a level that the original document sets without
    the markers of markdown, to write them as tight markdown lists.

    HEURISTIC. A paragraph is an item when:
    - it starts with one of the marker patterns of the book (e.g. "- " that a
      bullet is folded to, or "1) "), or
    - it lies within the span of a list that the book declares (see
      ImplicitListDeclaration), or
    - it lies within an indented block that starts with a lead word set in one
      of the list_item_fonts of the book. The paragraphs that the original
      document sets as lines that are all indented (a hanging indent, see
      Paragraph.is_one_printed_line) follow one another: the block is the run of
      them, from the first that starts with such a lead word. The first line of
      a paragraph of running text is indented too, but its other lines are not.
      Failure mode: a run of one-line paragraphs of running text that starts
      with a lead word. In a block, an item is a paragraph that starts with a
      lead word, the others go on with the item above it.
    A paragraph of such a span that starts with a lowercase letter and has no
    marker goes on with the item above it (see ImplicitListRole.CONTINUATION):
    an item starts with a capital. Failure mode: an item that starts with a
    lowercase letter is glued onto the item above it.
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
        page_fonts: PageFontRegistry | None = None,
        list_item_fonts: "tuple[str, ...] | list" = (),
    ) -> None:
        self.declarations = list(declarations)
        # The fonts of the lead words of the items of the indented blocks
        self._list_item_fonts = tuple(list_item_fonts)
        # The fonts of the pages, for the declarations that tell their items by
        # the font of their lead words (item_start_fonts)
        self._page_fonts = page_fonts if page_fonts is not None else PageFontRegistry()
        self._markers = [re.compile(pattern) for pattern in marker_patterns]

    def heuristic_annotate(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListPlacement]:
        """Return the placement of each sibling of a level.

        An entry is the (text, page number, is one printed line) of a paragraph,
        the last one being optional (False when left out); None stands for a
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
            text, page_number = entry[0], entry[1]
            enclosing = [span for span in spans if span.holds(index)]
            enclosing_lists = len(enclosing)
            marker_width = self._marker_width(text)
            if enclosing_lists:
                depth = enclosing_lists - 1
                if (
                    previous_item is not None
                    and previous_item.depth == depth
                    and not self._marker_width(text)
                    and self._goes_on_with_the_item_above(
                        text,
                        page_number,
                        max(enclosing, key=lambda span: span.first_index),
                    )
                ):
                    placements[index] = ImplicitListPlacement(
                        ImplicitListRole.CONTINUATION,
                        depth=depth,
                        tight=True,
                        content_indentation=previous_item.content_indentation,
                        comment_indentation=previous_item.content_indentation,
                    )
                    continue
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

    def _goes_on_with_the_item_above(
        self, text: str, page_number: int, declaration: ImplicitListSpan
    ) -> bool:
        """Whether a paragraph of the innermost list that encloses it
        goes on with the item above it: it starts with none of the item starts
        that the list declares (texts, or words set in the fonts of the lead
        words), or (none declared) with a lowercase letter."""
        if declaration.item_start_texts or declaration.item_start_fonts:
            return not (
                text.startswith(tuple(declaration.item_start_texts))
                or self._starts_with_a_lead_word(
                    text, page_number, declaration.item_start_fonts
                )
            )
        return text.lstrip()[:1].islower()

    def _starts_with_a_lead_word(
        self, text: str, page_number: int, fonts: "tuple[str, ...]"
    ) -> bool:
        """Whether a paragraph starts with a text that its page sets in one of
        the fonts."""
        if not fonts:
            return False
        for font_name, fragment in self._page_fonts.get(page_number):
            lead_word = fragment.strip()
            if (
                lead_word
                and FontBlockFinder.base_font_name(font_name) in fonts
                and text.startswith(lead_word)
            ):
                return True
        return False

    def starts_an_item(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that starts a page is the first line of an item,
        and thus no continuation of the paragraph above it.

        The paragraph is one when it starts with a marker, when it is the first
        item of a declared list, or when it is on a page that a declared list
        goes over (it then starts with a capital: an item that a page break cuts
        goes on with a lowercase letter).
        """
        if self._marker_width(text) or self._starts_with_a_lead_word(
            text, page_number, self._list_item_fonts
        ):
            return True
        for declaration in self.declarations:
            if page_number == declaration.start_page_number:
                if text.startswith(declaration.start_text):
                    return True
            elif (
                declaration.start_page_number < page_number
                and page_number <= declaration.end_page_number
                and not text.lstrip()[:1].islower()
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

    def _find_spans(self, entries: "list[tuple | None]") -> list[ImplicitListSpan]:
        """The span of each list found among the siblings of the level: the
        declared lists and the indented blocks. A declared list that starts
        elsewhere is not looked for here; one that starts here and ends nowhere
        is reported."""
        return self._find_declared_spans(entries) + self._find_indented_blocks(entries)

    def _find_indented_blocks(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListSpan]:
        """The runs of paragraphs set as one printed line each, from the first
        that starts with a lead word (see list_item_fonts)."""
        spans = []
        if not self._list_item_fonts:
            return spans
        index = 0
        while index < len(entries):
            if not self._is_one_printed_line(entries, index):
                index += 1
                continue
            run_end = index
            while self._is_one_printed_line(entries, run_end + 1):
                run_end += 1
            first_item = next(
                (
                    position
                    for position in range(index, run_end + 1)
                    if self._starts_with_a_lead_word(
                        entries[position][0],
                        entries[position][1],
                        self._list_item_fonts,
                    )
                ),
                None,
            )
            if first_item is not None:
                spans.append(
                    ImplicitListSpan(
                        first_item,
                        run_end,
                        item_start_fonts=self._list_item_fonts,
                    )
                )
            index = run_end + 1
        return spans

    @staticmethod
    def _is_one_printed_line(entries: "list[tuple | None]", index: int) -> bool:
        """Whether the entry is a paragraph set as one printed line."""
        if index >= len(entries) or entries[index] is None:
            return False
        return len(entries[index]) > 2 and bool(entries[index][2])

    def _find_declared_spans(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListSpan]:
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
            end = self._end_of_the_last_item(entries, end)
            spans.append(
                ImplicitListSpan(
                    start,
                    end,
                    declaration.item_start_texts,
                    declaration.item_start_fonts,
                )
            )
        return spans

    def _end_of_the_last_item(
        self, entries: "list[tuple | None]", last_item_index: int
    ) -> int:
        """The index of the last paragraph of the last item of a list: the
        paragraphs that follow the one starting it and start with a lowercase
        letter go on with it (a hanging indent cut the item), whatever the item
        starts that the list declares: a capital after the list is no more the
        list."""
        end = last_item_index
        while end + 1 < len(entries):
            following = entries[end + 1]
            if (
                following is None
                or self._marker_width(following[0])
                or not following[0].lstrip()[:1].islower()
            ):
                break
            end += 1
        return end

    @staticmethod
    def _find_item(
        entries: "list[tuple | None]",
        first_index: int,
        page_number: int,
        text_beginning: str,
    ) -> int | None:
        for index in range(first_index, len(entries)):
            entry = entries[index]
            if entry is None:
                continue
            text, entry_page_number = entry[0], entry[1]
            if entry_page_number == page_number and text.startswith(text_beginning):
                return index
        return None
