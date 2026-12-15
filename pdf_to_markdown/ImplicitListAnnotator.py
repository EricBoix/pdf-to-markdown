import logging
import re
from dataclasses import dataclass
from enum import Enum

from .Errors import ConverterError
from .FontBlockFinder import FontBlockFinder
from .ImplicitListDeclarationBase import ImplicitListDeclarationBase
from .ImplicitListFontBasedDeclaration import ImplicitListFontBasedDeclaration
from .ImplicitListLetteredDeclaration import ImplicitListLetteredDeclaration
from .ImplicitListMarkerBasedDeclaration import ImplicitListMarkerBasedDeclaration
from .ImplicitListSpannedDeclaration import ImplicitListSpannedDeclaration
from .PageGeometryRegistry import PageGeometryRegistry


class ImplicitListRole(Enum):
    """The role of a paragraph with respect to the implicit lists."""

    NONE = "none"
    # The paragraph is an item of a list that the original document sets with
    # no list marker of markdown (see ImplicitListAnnotator).
    ITEM = "item"
    # The paragraph goes on with the item above it: a line of the item that the
    # original document indents (a hanging indent) was cut as a paragraph. The
    # ImplicitListItemArranger merges it into that item.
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
    # The item is lettered (see ImplicitListLetteredDeclaration): the list that
    # it is nested in, a numbered one, places it (see NumberedListAnnotator).
    lettered: bool = False


@dataclass(frozen=True)
class ImplicitListSpan:
    """The paragraphs of a level that make a list: from the index of the first
    to the index of the last (both included), with what tells the items among
    them (see ImplicitListSpannedDeclaration and
    ImplicitListFontBasedDeclaration)."""

    first_index: int
    last_index: int
    item_start_texts: tuple[str, ...] = ()
    item_start_fonts: tuple[str, ...] = ()
    # The items are glued in paragraphs that are to be cut (see
    # ImplicitListGluedItemsDeclaration, ImplicitListFontBasedDeclaration and
    # ImplicitListItemArranger)
    cuts_paragraphs: bool = False
    # The items of the list are the paragraphs that start with a marker (see
    # ImplicitListMarkerBasedDeclaration): the other ones go on with the item
    # above them
    items_are_marked: bool = False

    def holds(self, index: int) -> bool:
        return self.first_index <= index <= self.last_index


class ImplicitListAnnotator:
    """Detects the lists of a level that the original document sets without
    the markers of markdown, to write them as tight markdown lists.

    HEURISTIC. A paragraph is an item when:
    - it starts with one of the markers of a marker based declaration of the
      book (see ImplicitListMarkerBasedDeclaration), or
    - it lies within the span of a list that the book declares (see
      ImplicitListSpannedDeclaration), or
    - it lies within an indented block that starts with a lead word that a font
      based declaration of the book declares (see
      ImplicitListFontBasedDeclaration).
    A declaration that has a page range is only looked at on the pages of that
    range.
    An item that the book declares (it starts with no marker of a marker based
    declaration) is written with a marker added (ADDED_MARKER), unless it bears
    a marker of markdown already (a number and a full stop, a number and a
    parenthesis, a dash...): `1. Procrastination` stays an item of an ordered
    list. Failure mode: an item that starts with a number and a full stop that
    is no marker (e.g. "2017. The year") is written without a marker added.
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
    # How many characters (whitespaces left aside) of a text are compared with the
    # text of a page to tell whether it starts at a lead word
    LEAD_WORD_PREFIX_LENGTH = 24
    # The markers of markdown that start an item (a number and a full stop or a
    # parenthesis, or a bullet): an item that bears one has no marker added
    MARKDOWN_LIST_MARKER = re.compile(r"(?:\d+[.)]|[-*+]) ")
    # How much the content of an item is indented in the list that encloses it
    INDENTATION_PER_DEPTH = 2

    def __init__(
        self,
        declarations: "tuple[ImplicitListDeclarationBase, ...] | list" = (),
        page_geometries: PageGeometryRegistry | None = None,
    ) -> None:
        # The declarations of the book, by kind
        self.declarations: list[ImplicitListSpannedDeclaration] = []
        self._font_based_declarations: list[ImplicitListFontBasedDeclaration] = []
        self._marker_based_declarations: list[ImplicitListMarkerBasedDeclaration] = []
        for declaration in declarations:
            if isinstance(declaration, ImplicitListSpannedDeclaration):
                self.declarations.append(declaration)
            elif isinstance(declaration, ImplicitListFontBasedDeclaration):
                self._font_based_declarations.append(declaration)
            elif isinstance(declaration, ImplicitListMarkerBasedDeclaration):
                self._marker_based_declarations.append(declaration)
            else:
                raise ConverterError(
                    f"{type(declaration).__name__} is no declaration of an "
                    "implicit list."
                )
        # The geometry of the pages, for the declarations that tell their items by
        # the font of their lead words (see ImplicitListFontBasedDeclaration)
        self._page_geometries = (
            page_geometries if page_geometries is not None else PageGeometryRegistry()
        )
        # The text of the pages without whitespaces, with the offset and the font
        # of each of its fragments (see _page_stream), kept once built
        self._page_streams: dict[int, tuple[str, list[tuple[int, str]]]] = {}

    def heuristic_annotate(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListPlacement]:
        """Return the placement of each sibling of a level.

        An entry is the (text, page number, is one printed line) of a paragraph,
        the last one being optional (False when left out); None stands for a
        sibling that is not a paragraph (a table, a sub-chapter): such a
        sibling ends any list.
        """
        spans = self.find_spans(entries)
        placements = [ImplicitListPlacement()] * len(entries)
        previous_item: ImplicitListPlacement | None = None
        for index, entry in enumerate(entries):
            if entry is None:
                previous_item = None
                continue
            placement, previous_item = self._place_paragraph(
                index, entry[0], entry[1], spans, previous_item
            )
            if placement is not None:
                placements[index] = placement
        return placements

    def _place_paragraph(
        self,
        index: int,
        text: str,
        page_number: int,
        spans: list[ImplicitListSpan],
        previous_item: ImplicitListPlacement | None,
    ) -> "tuple[ImplicitListPlacement | None, ImplicitListPlacement | None]":
        """The placement of the paragraph at the index (None when it has no place
        in a list), and the item that the next paragraph follows: the item above
        it, which this paragraph may be, may continue, or may end."""
        enclosing = [span for span in spans if span.holds(index)]
        enclosing_lists = len(enclosing)
        marker_width = self._marker_width(text, page_number)
        if (
            enclosing_lists
            and not marker_width
            and max(enclosing, key=lambda span: span.first_index).items_are_marked
            and self._markdown_marker_width(text)
        ):
            # A numbered item ends the list of the items that bear a marker
            return None, None
        if self.is_lettered_item(text, page_number):
            placement = ImplicitListPlacement(ImplicitListRole.ITEM, lettered=True)
            return placement, placement
        if (
            previous_item is not None
            and previous_item.lettered
            and not self._markdown_marker_width(text)
            and self._is_on_a_lettered_page(page_number)
        ):
            # The next printed line of a lettered item
            return (
                ImplicitListPlacement(ImplicitListRole.CONTINUATION, tight=True),
                previous_item,
            )
        if enclosing_lists:
            depth = enclosing_lists - 1
            if (
                previous_item is not None
                and previous_item.depth == depth
                and not marker_width
                and self._goes_on_with_the_item_above(
                    text,
                    page_number,
                    max(enclosing, key=lambda span: span.first_index),
                )
            ):
                return (
                    ImplicitListPlacement(
                        ImplicitListRole.CONTINUATION,
                        depth=depth,
                        tight=True,
                        content_indentation=previous_item.content_indentation,
                        comment_indentation=previous_item.content_indentation,
                    ),
                    previous_item,
                )
            markdown_marker_width = self._markdown_marker_width(text)
            added_marker = "" if markdown_marker_width else self.ADDED_MARKER
            content_width = markdown_marker_width or len(self.ADDED_MARKER)
        elif marker_width:
            depth = 0
            markdown_marker_width = self._markdown_marker_width(text)
            added_marker = "" if markdown_marker_width else self.ADDED_MARKER
            content_width = markdown_marker_width or len(self.ADDED_MARKER)
        else:
            return None, None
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
        return placement, placement

    def _goes_on_with_the_item_above(
        self, text: str, page_number: int, declaration: ImplicitListSpan
    ) -> bool:
        """Whether a paragraph of the innermost list that encloses it
        goes on with the item above it: it starts with none of the item starts
        that the list declares (texts, or words set in the fonts of the lead
        words), or (none declared) with a lowercase letter. When the markers tell
        the items, a paragraph that starts with none goes on."""
        if declaration.items_are_marked:
            return True
        if declaration.item_start_texts or declaration.item_start_fonts:
            return not (
                text.startswith(tuple(declaration.item_start_texts))
                or self._starts_with_a_lead_word(
                    text, page_number, declaration.item_start_fonts
                )
            )
        return text.lstrip()[:1].islower()

    def _is_on_a_lettered_page(self, page_number: int) -> bool:
        return any(
            isinstance(declaration, ImplicitListLetteredDeclaration)
            and declaration.covers(page_number)
            for declaration in self._marker_based_declarations
        )

    def is_lettered_item(self, text: str, page_number: int) -> bool:
        """Whether a paragraph on a page starts with the letter of a lettered
        item (see ImplicitListLetteredDeclaration)."""
        return any(
            isinstance(declaration, ImplicitListLetteredDeclaration)
            and declaration.covers(page_number)
            and declaration.marker_width(text)
            for declaration in self._marker_based_declarations
        )

    def _markdown_marker_width(self, text: str) -> int:
        """The width of the marker of markdown that starts a text, 0 when it has
        none."""
        match = self.MARKDOWN_LIST_MARKER.match(text)
        return match.end() if match else 0

    def _lead_word_fonts(self, page_number: int) -> tuple[str, ...]:
        """The fonts of the lead words that the font based declarations that
        look at the page declare."""
        return tuple(
            font
            for declaration in self._font_based_declarations
            if declaration.covers(page_number)
            for font in declaration.item_start_fonts
        )

    def _page_stream(self, page_number: int) -> tuple[str, list[tuple[int, str]]]:
        """The text of the page that the geometry was read for, without
        whitespaces, and for each of its spans (that holds text) the offset where it
        starts in it and the base name of its font. The spans are read in the order
        of the page: the lines from the top, the spans of a line from the left."""
        if page_number not in self._page_streams:
            parts: list[str] = []
            starts: list[tuple[int, str]] = []
            offset = 0
            geometry = self._page_geometries.get_geometry(page_number)
            for span in geometry.spans if geometry is not None else ():
                compact_fragment = "".join(span.text.split())
                if compact_fragment:
                    starts.append(
                        (offset, FontBlockFinder.base_font_name(span.font_name))
                    )
                parts.append(compact_fragment)
                offset += len(compact_fragment)
            self._page_streams[page_number] = ("".join(parts), starts)
        return self._page_streams[page_number]

    def _starts_with_a_lead_word(
        self, text: str, page_number: int, fonts: "tuple[str, ...]"
    ) -> bool:
        """Whether a text (a paragraph, or a sentence of one) starts where its page
        sets a fragment in one of the fonts: the beginning of the text is the text
        of the page from the start of that fragment on. A sentence that merely
        starts with the words of a lead word, further in an item, does not."""
        if not fonts:
            return False
        stream, starts = self._page_stream(page_number)
        prefix = "".join(text.split())[: self.LEAD_WORD_PREFIX_LENGTH]
        if not prefix:
            return False
        return any(
            font in fonts and stream.startswith(prefix, offset)
            for offset, font in starts
        )

    def starts_an_item(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that starts a page is the first line of an item,
        and thus no continuation of the paragraph above it.

        The paragraph is one when it starts with a marker, when it is the first
        item of a declared list, or when it is on a page that a declared list
        goes over (it then starts with a capital: an item that a page break cuts
        goes on with a lowercase letter).
        """
        if self._marker_width(text, page_number) or self._starts_with_a_lead_word(
            text, page_number, self._lead_word_fonts(page_number)
        ):
            return True
        return any(
            declaration.starts_an_item(text, page_number)
            for declaration in self.declarations
        )

    def ends_a_list(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that ends a page is the last item of a declared
        list: what starts the next page does not continue it (unless it goes on
        with a lowercase letter, as an item that the page break cuts)."""
        return any(
            declaration.ends_the_list(text, page_number)
            for declaration in self.declarations
        )

    def _marker_width(self, text: str, page_number: int) -> int:
        """The width of the marker that starts a text on a page, 0 when it has
        none (the marker based declarations that look at the page are asked)."""
        for declaration in self._marker_based_declarations:
            if not declaration.covers(page_number):
                continue
            width = declaration.marker_width(text)
            if width:
                return width
        return 0

    def find_spans(self, entries: "list[tuple | None]") -> list[ImplicitListSpan]:
        """The span of each list found among the siblings of the level: the
        declared lists and the lists told by their lead words. A declared list
        that starts elsewhere is not looked for here; one that starts here and ends
        nowhere is reported."""
        return (
            self._find_declared_spans(entries)
            + self._find_lead_word_spans(entries)
            + self._find_marker_spans(entries)
        )

    def starts_an_item_in(
        self, span: ImplicitListSpan, text: str, page_number: int
    ) -> bool:
        """Whether a text (a paragraph, or a sentence of one) on a page starts an
        item of the list: it starts with the beginning of an item that the list
        declares, or with a lead word."""
        return text.startswith(span.item_start_texts) or self._starts_with_a_lead_word(
            text, page_number, span.item_start_fonts
        )

    def _find_lead_word_spans(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListSpan]:
        """The span of the lists of each font based declaration."""
        spans = []
        for declaration in self._font_based_declarations:
            if declaration.indented_lines:
                spans += [
                    ImplicitListSpan(
                        first_item,
                        last_item,
                        item_start_fonts=declaration.item_start_fonts,
                    )
                    for first_item, last_item in self._find_indented_blocks(
                        entries,
                        declaration,
                        lambda text, page_number: self._starts_with_a_lead_word(
                            text, page_number, declaration.item_start_fonts
                        ),
                    )
                ]
            else:
                spans += self._find_span_of_lead_words(entries, declaration)
        return spans

    def _find_marker_spans(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListSpan]:
        """The span of the lists of each marker based declaration whose items are
        cut in several paragraphs, one per printed line."""
        spans = []
        for declaration in self._marker_based_declarations:
            if declaration.indented_lines:
                spans += [
                    ImplicitListSpan(first_item, last_item, items_are_marked=True)
                    for first_item, last_item in self._find_indented_blocks(
                        entries,
                        declaration,
                        lambda text, page_number: bool(declaration.marker_width(text)),
                    )
                ]
        return spans

    def _find_span_of_lead_words(
        self,
        entries: "list[tuple | None]",
        declaration: ImplicitListFontBasedDeclaration,
    ) -> list[ImplicitListSpan]:
        """The span from the first to the last paragraph that starts with a lead
        word, on the pages that the declaration looks at."""
        lead_word_indexes = [
            index
            for index, entry in enumerate(entries)
            if entry is not None
            and declaration.covers(entry[1])
            and self._starts_with_a_lead_word(
                entry[0], entry[1], declaration.item_start_fonts
            )
        ]
        if not lead_word_indexes:
            return []
        return [
            ImplicitListSpan(
                lead_word_indexes[0],
                lead_word_indexes[-1],
                item_start_fonts=declaration.item_start_fonts,
                cuts_paragraphs=True,
            )
        ]

    def _find_indented_blocks(
        self,
        entries: "list[tuple | None]",
        declaration: ImplicitListDeclarationBase,
        starts_an_item,
    ) -> list[tuple[int, int]]:
        """The (first item, last paragraph) of the runs of paragraphs set as one
        printed line each, from the first that starts an item (the test given).
        A paragraph on a page that the declaration does not look at ends the
        run."""
        blocks = []
        index = 0
        while index < len(entries):
            if not self._is_one_printed_line(entries, index, declaration):
                index += 1
                continue
            run_end = index
            while self._is_one_printed_line(entries, run_end + 1, declaration):
                run_end += 1
            first_item = next(
                (
                    position
                    for position in range(index, run_end + 1)
                    if starts_an_item(entries[position][0], entries[position][1])
                ),
                None,
            )
            if first_item is not None:
                blocks.append((first_item, run_end))
            index = run_end + 1
        return blocks

    @staticmethod
    def _is_one_printed_line(
        entries: "list[tuple | None]",
        index: int,
        declaration: ImplicitListDeclarationBase,
    ) -> bool:
        """Whether the entry is a paragraph set as one printed line, on a page
        that the declaration looks at."""
        if index >= len(entries) or entries[index] is None:
            return False
        entry = entries[index]
        return len(entry) > 2 and bool(entry[2]) and declaration.covers(entry[1])

    def _find_declared_spans(
        self, entries: "list[tuple | None]"
    ) -> list[ImplicitListSpan]:
        spans = []
        for declaration in self.declarations:
            start = self._find_item(
                entries, 0, declaration.first_item_is_on, declaration.first_item_start
            )
            if start is None:
                continue
            end = self._find_item(
                entries, start, declaration.last_item_is_on, declaration.last_item_start
            )
            if end is None:
                self._logger.warning(
                    f"{declaration.warning_message}: the last item of this implicit "
                    f"list ({declaration.last_item_start!r}) is not found: the "
                    "list is left as paragraphs."
                )
                continue
            end = self._end_of_the_last_item(entries, end)
            spans.append(
                ImplicitListSpan(
                    start,
                    end,
                    declaration.item_start_texts,
                    cuts_paragraphs=declaration.cuts_paragraphs,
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
                or self._marker_width(following[0], following[1])
                or not following[0].lstrip()[:1].islower()
            ):
                break
            end += 1
        return end

    @staticmethod
    def _find_item(
        entries: "list[tuple | None]",
        first_index: int,
        is_on_page,
        text_beginning: str,
    ) -> int | None:
        for index in range(first_index, len(entries)):
            entry = entries[index]
            if entry is None:
                continue
            text, entry_page_number = entry[0], entry[1]
            if is_on_page(entry_page_number) and text.startswith(text_beginning):
                return index
        return None
