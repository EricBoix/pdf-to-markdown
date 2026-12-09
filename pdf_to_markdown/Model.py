from abc import ABC
from typing import Generic, TypeVar
import nltk
from mdutils.mdutils import MdUtils

# Ensure NLTK data is available (downloads once if missing)
for resource, path in [
    ("punkt_tab", "tokenizers/punkt_tab"),
]:
    try:
        nltk.data.find(path)
    except LookupError:
        nltk.download(resource, quiet=True)
import logging

from .Errors import ConverterError
from .NumberedListAnnotator import (
    NumberedListAnnotator,
    NumberedListPlacement,
    NumberedListRole,
)
from .ImplicitListAnnotator import (
    ImplicitListAnnotator,
    ImplicitListPlacement,
    ImplicitListRole,
)
from .LineWrapper import LineWrapper
from .PageLayout import PageLayout
from .DebugComments import DebugComments
from .PageMarker import PageMarker
from .TableRegistry import SpanningCellText

# Type variable for sublevel types in DocumentHierarchicalLevel
T = TypeVar("T", bound="DocumentHierarchicalLevel | None")
# Type variable for the leaves that a DocumentHierarchicalLevel holds directly
# (see ParagraphLeaf and ChapterLeaf)
L = TypeVar("L")


class Numbered:
    def __init__(self) -> None:
        # Numbering of this hierarchical level is the position within the
        # container of the owning hierarchical level. Note that this numbering
        # is for human consumption and thus starts at 1, not 0.
        self._number: int | None = None

    @property
    def number(self) -> int | None:
        return self._number

    def set_number(self, number: int) -> None:
        self._number = number


class Parent:
    """Reference to a higher level within a hierarchy."""

    def __init__(self) -> None:
        self._owning_hierarchical_level = None

    def set_owning_hierarchical_level(self, parent) -> None:
        self._owning_hierarchical_level = parent

    @property
    def owning_hierarchical_level(self) -> "DocumentHierarchicalLevel | None":
        return self._owning_hierarchical_level

    @property
    def hierarchical_toplevel(self) -> "DocumentHierarchicalLevel | None":
        level = self
        while level.owning_hierarchical_level:
            level = level.owning_hierarchical_level
        return level


class Sentence(Numbered, Parent):
    """
    A sentence _has_ a Layout (a page identifier for the reader to retrieve it)
    """

    def __init__(self, text: str, layout: PageLayout) -> None:
        self.text = text
        self.page_layout = layout.__copy__()

    def append(self, other: "Sentence") -> None:
        """
        Append text to the current sentence.
        """
        self.text += " " + other.text

    def get_document_reference_long(self) -> str:
        # Paragraphs are nameless so we must grab the grand-parent
        owner_name = (
            self.owning_hierarchical_level.owning_hierarchical_level.name
            if self.owning_hierarchical_level
            else "unknown"
        )
        paragraph_number = (
            self.owning_hierarchical_level.number
            if self.owning_hierarchical_level
            else "unknown"
        )
        page_reader = self.page_layout.reader_page_number if self.page_layout else "?"

        return f"Source document: {self.hierarchical_toplevel.get_title()}, Chapter: {owner_name}, paragraph number {paragraph_number}, sentence number {self._number} on page {page_reader}"


class DocumentHierarchicalLevel(ABC, Generic[T, L], Numbered, Parent):
    """
    A chapter, a sub-chapter, a sub-sub-chapter, with an optional list of sublevels.
    The type parameter T specifies the allowed sublevel type (a level) and the
    type parameter L the leaves that this level holds directly.
    """

    # Trailing punctuation characters that markdownlint rule MD026 rejects in
    # a header (the rule's default set, which notably excludes '?').
    HEADER_TRAILING_PUNCTUATION = ".,;:!。，；：！"
    MARKDOWNLINT_DISABLE_MD026 = "<!-- markdownlint-disable-line MD026 -->"

    _logger = logging.getLogger("pdf_to_markdown")

    def __init__(self, name: str) -> None:
        Numbered.__init__(self)
        Parent.__init__(self)
        self.name: str = name
        if not self.name:
            self._logger.warning(
                "DocumentHierarchicalLevel created with no given name."
            )
        # The text capturing this level as extracted from the original document.
        # Note that this text is only used in order to construct this model
        # during the hierarchical breakdown. Eventually all the text content
        # will end up (copied) in the Sentence (leaves of the hierarchy) or
        # intermediate level titles (e.g. chapter title)
        self.text: str = None
        # The optional sub-hierarchical levels of this one
        self.sublevels: list[T | L] | None = None
        # The page where this Hierarchical level is encountered within the
        # original document
        self.page_layout: PageLayout | None = None

    def get_text_with_layout(self) -> list:
        # Used to get some (artificial) genericity with DocumentHierarchicalRoot
        # where the original document text is stored in pages that have both
        # a text and a layout_page attribute.
        return [self]

    def add_sublevel(self, sublevel: T | L) -> None:
        if not self.sublevels:
            self.sublevels = list()
        self.sublevels.append(sublevel)
        sublevel.set_owning_hierarchical_level(self)

    def get_sublevel(self, index: int) -> T | L:
        sublevels = self.get_sublevels()
        if not sublevels or index >= len(sublevels):
            raise ConverterError(
                f"Sublevel index {index} out of bounds: should be smaller than {len(sublevels) if sublevels else 0}"
            )
        return sublevels[index]

    def get_last_sublevel(self) -> T | L | None:
        sublevels = self.get_sublevels()
        if not sublevels:
            self._logger.warning("No sublevels found.")
            return None
        return sublevels[-1]

    def remove_sublevel(self, sublevel: T | L) -> None:
        """
        Remove a sublevel from this hierarchical level.
        """
        if self.sublevels and sublevel in self.sublevels:
            self.sublevels.remove(sublevel)
        else:
            raise ValueError("Sublevel not found.")

    def get_sublevels(self) -> list[T | L] | None:
        """The elements of the document that this level holds (the page breaks,
        that are no element, are left aside; see get_sublevels_with_page_breaks).
        None when it has no sublevel at all."""
        if self.sublevels is None or not any(
            isinstance(sublevel, PageBreak) for sublevel in self.sublevels
        ):
            return self.sublevels
        return [
            sublevel
            for sublevel in self.sublevels
            if not isinstance(sublevel, PageBreak)
        ]

    def get_sublevels_with_page_breaks(self) -> list | None:
        """The sublevels as they are written: the page breaks (see PageBreak) stand
        between the elements that are on different pages."""
        return self.sublevels

    def leaves_in_reading_order(self):
        """The paragraphs (the blockquotes among them), tables and page breaks
        under this level, whatever their depth, in reading order.

        A level with no sublevel has no leaf.
        """
        for sublevel in self.get_sublevels_with_page_breaks() or []:
            if isinstance(sublevel, (Paragraph, Table, PageBreak)):
                yield sublevel
            elif isinstance(sublevel, DocumentHierarchicalLevel):
                yield from sublevel.leaves_in_reading_order()
            else:
                raise ConverterError(
                    f"{type(sublevel).__name__} found among the sublevels of "
                    f"{self.name!r}: expected a level or a leaf (a Paragraph, a "
                    "Table or a PageBreak)."
                )

    def set_name(self, name: str) -> None:
        self.name = name

    def append_text(self, text: str) -> None:
        if self.text:
            self.text += text
        else:
            self.text = text

    def renumber_sublevels(self) -> None:
        if self.sublevels:
            # A page break is no element of the document: it takes no number
            # (and does not shift the ones of the elements).
            numbered_sublevels = [
                sublevel
                for sublevel in self.sublevels
                if not isinstance(sublevel, PageBreak)
            ]
            for index, sublevel in enumerate(numbered_sublevels, start=1):
                sublevel.set_number(index)

    def has_page_number(self, page_number) -> bool:
        return self.page_layout.page_number == page_number

    def _get_document_reference_long_of_owned_level(self, reference_start: str) -> str:
        """The reference within the document of a level that is owned by another
        level, for human consumption: the given start of the reference, then
        the name of the owning level and the pages of this level."""
        owner_name = (
            self.owning_hierarchical_level.name
            if self.owning_hierarchical_level
            else "unknown"
        )
        page_reader = self.page_layout.reader_page_number if self.page_layout else "?"
        page_num = self.page_layout.page_number if self.page_layout else "?"
        return (
            reference_start
            # Just to add parentheses
            + repr(owner_name)
            + ", page "
            + str(page_reader)
            + " (index page number "
            + str(page_num)
            + ")"
        )

    def get_first_sublevel_of_given_page(self, page_number) -> T | L | None:
        for sublevel in self.sublevels:
            if isinstance(sublevel, PageBreak):
                continue
            if sublevel.page_layout.page_number == page_number:
                return sublevel
        self._logger.warning(
            f"unable to find the first sublevel of page number {page_number} in hierarchy {self.name}"
        )
        return None

    def get_last_sublevel_of_given_page(self, page_number) -> T | L | None:
        sublevel_of_that_page = None
        for sublevel in self.sublevels:
            if isinstance(sublevel, PageBreak):
                continue
            if sublevel.page_layout.page_number == page_number:
                sublevel_of_that_page = sublevel
        if sublevel_of_that_page is None:
            self._logger.warning(
                f"unable to find the last sublevel of page number {page_number} in hierarchy {self.name}"
            )
        return sublevel_of_that_page

    def describe(self) -> str:
        """What the messages call this level (the chapters tell their label and
        their depth in the hierarchy of the book)."""
        return f"{type(self).__name__} {self.name!r}"

    @staticmethod
    def describe_owner(owner: "DocumentHierarchicalLevel | None") -> str:
        """What the messages call the level that owns something."""
        return "no level" if owner is None else owner.describe()

    def merge(self, other: "DocumentHierarchicalLevel") -> None:
        """
        Concatenate another DocumentHierarchicalLevel to this one and dispose
        of the other. This method assumes that this instance and the other DocumentHierarchicalLevel both share the same hierarchical parent.
        """
        if type(self) is not type(other):
            raise ConverterError("Cannot merge two different types.")
        if self.owning_hierarchical_level != other.owning_hierarchical_level:
            if type(self.owning_hierarchical_level) is not type(
                other.owning_hierarchical_level
            ):
                # We should inquire further but we are probably in the case
                # where:
                #  - self and other are both paragraphs
                #  - type(parent(self)) is a TopLevelChapter
                #  - type(parent(other)) is a MesoChapter (that belongs
                #    to the same TopLevelChapter)
                # Although the paragraphs follow themselves, they do not share
                # the same parent (but the same grand-parent).
                self._logger.warning(
                    f"Choosing not to merge {self} and {other}, because"
                )
                self._logger.warning(
                    f"their respective parent are of different types, that"
                )
                self._logger.warning(
                    f"are {self.describe_owner(self.owning_hierarchical_level)} and {self.describe_owner(other.owning_hierarchical_level)}."
                )
                return
            else:
                self._logger.warning(
                    f"Choosing not to merge {self} from page {self.page_layout.page_number} and {other} from page {other.page_layout.page_number}, because they are not siblings: their parents are {self.describe_owner(self.owning_hierarchical_level)} and {self.describe_owner(other.owning_hierarchical_level)}."
                )
                return
        if self.owning_hierarchical_level is None:
            raise ConverterError(
                "DocumentHierarchicalLevel has no owning hierarchical level."
            )
        self.sublevels.extend(other.sublevels)
        self.owning_hierarchical_level.remove_sublevel(other)
        self.owning_hierarchical_level.renumber_sublevels()

    @classmethod
    def get_header_line(cls, name: str, level: int) -> str:
        """The (atx) markdown header of the given name, at the given level."""
        header = "#" * level + " " + name
        if name.endswith(tuple(cls.HEADER_TRAILING_PUNCTUATION)):
            # The punctuation legitimately comes from the original document:
            # silence markdownlint (MD026) for this very line only.
            header += DebugComments.only_if_enabled(cls.MARKDOWNLINT_DISABLE_MD026)
        return header

    def to_markdown(self, md_file: MdUtils, level, page_markers: bool = False) -> None:
        """
        Add this hierarchical level's content to the given MdUtils object.

        When page_markers is set, the page breaks (see PageBreak) are written as
        page markers (see PageMarker): they are skipped otherwise.
        """
        if not self.name:
            raise ConverterError("No name for markdown conversion.")
        # MdUtils.new_header() ends with a newline and MdUtils.new_paragraph()
        # starts with two newlines: a header followed by a paragraph would thus
        # get two blank lines instead of one. Hence we write the (atx) header
        # ourselves, without its trailing newline.
        header = self.get_header_line(self.name, level)
        self._write_after_blank_line(md_file, header)
        # (The page breaks are no sublevel of the document: get_sublevels leaves
        # them aside.)
        if self.get_sublevels() and not isinstance(
            self.get_sublevels()[0], (Paragraph, Table)
        ):
            # A sub header (unlike a paragraph) does not start with a blank
            # line of its own: provide the blank line separating the headers.
            md_file.write("\n")
        if self.sublevels:
            self._heuristic_annotate_numbered_lists()
            self._heuristic_annotate_implicit_lists()
            self.write_sublevels_to_markdown(
                md_file, self.get_sublevels_with_page_breaks(), level + 1, page_markers
            )
        self._end_with_a_newline(md_file)

    @staticmethod
    def _end_with_a_newline(md_file: MdUtils) -> None:
        """A level ends with a newline, but the text never ends with more than a
        blank line: the levels that end together (the last section of the last
        sub-chapter of a chapter) must not stack their newlines (markdownlint rule
        MD012)."""
        previous_text = md_file.file_data_text
        trailing_newlines = len(previous_text) - len(previous_text.rstrip("\n"))
        if trailing_newlines < 2:
            md_file.new_line()

    @staticmethod
    def write_sublevels_to_markdown(
        md_file: MdUtils, sublevels: list, level, page_markers: bool
    ) -> None:
        """Add the sublevels (levels, leaves and page breaks) to the given MdUtils
        object, in order. A page break is written in the way the element that
        follows it needs (see PageBreak)."""
        for index, sublevel in enumerate(sublevels):
            if sublevel is None:
                continue
            if isinstance(sublevel, PageBreak):
                following = sublevels[index + 1] if index + 1 < len(sublevels) else None
                sublevel.to_markdown(md_file, level, page_markers, following)
            else:
                sublevel.to_markdown(md_file, level, page_markers=page_markers)

    @staticmethod
    def _write_after_blank_line(md_file: MdUtils, text: str) -> None:
        """Write the text on a line of its own, after one blank line."""
        # markdownlint rule MD022 requires a blank line before a header, that
        # is two newlines. What precedes depends on the previous sibling: a
        # paragraph does not end with a newline (MdUtils.new_paragraph()
        # starts with two newlines, but does not end with any) whereas a
        # level ends with a newline.
        previous_text = md_file.file_data_text
        trailing_newlines = len(previous_text) - len(previous_text.rstrip("\n"))
        missing_newlines = 1 if not previous_text else max(0, 2 - trailing_newlines)
        md_file.write("\n" * missing_newlines + text)

    def _heuristic_annotate_numbered_lists(self) -> None:
        """Tell each paragraph its place in the numbered lists of this level.

        Heuristic, see NumberedListAnnotator. Nothing is done when the
        document has the numbered list heuristics disabled.
        """
        if not getattr(
            self.hierarchical_toplevel, "numbered_list_heuristics_enabled", True
        ):
            return
        # (A page break is transparent: a numbered list goes on across it.)
        sublevels = self.get_sublevels()
        paragraph_texts = [
            self._get_text_for_list_heuristics(sublevel) for sublevel in sublevels
        ]
        placements = NumberedListAnnotator().heuristic_annotate(paragraph_texts)
        for sublevel, placement in zip(sublevels, placements):
            if isinstance(sublevel, (Paragraph, Table)):
                sublevel.numbered_list_placement = placement

    def _heuristic_annotate_implicit_lists(self) -> None:
        """Tell each paragraph its place in the lists of this level that the
        original document sets without the markers of markdown, to write them
        as tight lists.

        Heuristic, see ImplicitListAnnotator. Nothing is done when the document
        declares neither list item markers nor lists.
        """
        declarations = getattr(
            self.hierarchical_toplevel, "implicit_list_declarations", ()
        )
        marker_patterns = getattr(
            self.hierarchical_toplevel, "list_item_marker_patterns", ()
        )
        list_item_fonts = getattr(self.hierarchical_toplevel, "list_item_fonts", ())
        if not declarations and not marker_patterns and not list_item_fonts:
            return
        sublevels = self.get_sublevels()
        entries = [
            (
                (
                    sublevel.get_markdown_text(),
                    sublevel.page_layout.page_number,
                    sublevel.is_one_printed_line,
                )
                # (A caption stands apart from the running text, items included)
                if isinstance(sublevel, Paragraph)
                and not isinstance(sublevel, CaptionParagraph)
                else None
            )
            for sublevel in sublevels
        ]
        placements = ImplicitListAnnotator(
            declarations,
            marker_patterns,
            getattr(self.hierarchical_toplevel, "page_fonts", None),
            getattr(self.hierarchical_toplevel, "list_item_fonts", ()),
        ).heuristic_annotate(entries)
        for sublevel, placement in zip(sublevels, placements):
            if isinstance(sublevel, Paragraph):
                sublevel.implicit_list_placement = placement

    @staticmethod
    def _get_text_for_list_heuristics(sublevel) -> "str | object | None":
        """What the NumberedListAnnotator is told about a sublevel."""
        if isinstance(sublevel, Paragraph):
            return sublevel.get_markdown_text()
        if isinstance(sublevel, Table):
            return NumberedListAnnotator.TABLE_SIBLING
        # Any other sibling (e.g. a sub-chapter) ends the lists.
        return None


class Paragraph(DocumentHierarchicalLevel[None, "ParagraphLeaf"]):
    """
    A list of sentences. Lowest level in the document hierarchy.
    Sentence is a leaf and not a DocumentHierarchicalLevel.
    A paragraph holds no level (T is None) but leaves (see ParagraphLeaf, defined
    once PageBreak is: hence the forward reference).
    """

    def __init__(self, layout: PageLayout) -> None:
        """A paragraph is a set of sentences"""
        DocumentHierarchicalLevel.__init__(self, name="Paragraph")
        self.page_layout = layout
        # Set by the owning level when converting to markdown
        self.numbered_list_placement = NumberedListPlacement()
        # Set by the owning level when converting to markdown (see
        # ImplicitListAnnotator)
        self.implicit_list_placement = ImplicitListPlacement()
        # Whether the original document sets the paragraph as one printed line,
        # as the lines of a list whose items are all indented are (see
        # ImplicitListAnnotator). Set by the LevelBreaker.
        self.is_one_printed_line = False

    remove_sentence = DocumentHierarchicalLevel.remove_sublevel
    # (The page breaks among the sentences are left aside.)
    get_sentences = DocumentHierarchicalLevel.get_sublevels

    def get_document_reference_long(self) -> str:
        # A reference within the document for human consumption.
        return self._get_document_reference_long_of_owned_level(
            "Paragraph " + str(self._number) + " of subchapter "
        )

    def to_markdown(
        self,
        md_file: MdUtils,
        dummy_level,
        page_markers: bool = False,
    ) -> None:
        """
        Add this paragraph's content to the given MdUtils object.
        Overrides base class to output sentences instead of sublevels.

        The page break that precedes the paragraph is written by the owning
        level (see PageBreak), those within the paragraph by _get_markdown_lines.
        """
        sentences = self.get_sentences()
        if not sentences:
            self._logger.warning("Useless paragraph with no sentences.")
            self._logger.warning("Optimisation inquiry required.")
            return
        # Note: we can not delegate the markdown generation to
        # Sentence.to_markdown() since we would have to use md_file.new_line()
        # which (as expected) adds an unwanted mandatory line break
        if self.implicit_list_placement.role == ImplicitListRole.CONTINUATION:
            self._write_continuation_of_item(md_file, page_markers)
        elif self.implicit_list_placement.tight:
            # The item of a list follows the item above it on the next line
            # (a blank line would turn a tight list into a loose one)
            md_file.write("\n" + self._get_markdown_lines(page_markers))
        else:
            md_file.new_paragraph(self._get_markdown_lines(page_markers))

    def _write_continuation_of_item(self, md_file: MdUtils, page_markers: bool) -> None:
        """Write a paragraph that goes on with the item above it (see
        ImplicitListRole.CONTINUATION) on the line of the item. A page marker
        stands between the two when asked for: the text then goes on the line
        below the marker, at the column of the content of the item."""
        # (The original indentation of the line is dropped: the line is placed
        # on the item, not at its original column)
        text = self._get_markdown_lines(page_markers).lstrip()
        owner_sublevels = (
            self.owning_hierarchical_level.get_sublevels_with_page_breaks()
        )
        index = next(
            position
            for position, sublevel in enumerate(owner_sublevels)
            if sublevel is self
        )
        marker_above = (
            page_markers
            and index > 0
            and isinstance(owner_sublevels[index - 1], PageBreak)
        )
        if marker_above:
            indentation = " " * self.implicit_list_placement.content_indentation
            md_file.write("\n" + indentation + text)
        else:
            md_file.write(" " + text)

    def get_markdown_text(self) -> str:
        """The text of the paragraph, as written in markdown (no list role)."""
        return " ".join([sentence.text for sentence in self.get_sentences()])

    # What every line of the paragraph starts with (e.g. "> " of a blockquote)
    LINE_MARKER = ""

    def _get_markdown_lines(self, page_markers: bool = False) -> str:
        """The paragraph as emitted: list role applied, then lines broken.

        The lines are broken last, once the numbered list role is known (it
        provides the indentation of the lines and an optional trailing note),
        at the end of sentences when possible (see LineWrapper). Lines are
        only separated by a single newline: no new paragraph is introduced.

        A page break between two sentences (see PageBreak) is, when the page
        markers are asked for, a line of its own, between the two sentences.
        """
        placement = self.numbered_list_placement
        failed = placement.role == NumberedListRole.FAILED
        line_prefix = ("" if failed else " " * placement.indentation) + self.LINE_MARKER
        # What the lines after a marker on a line of its own start with
        inside_prefix = (
            ""
            if failed
            else " "
            * NumberedListAnnotator.indentation_inside(
                self.get_markdown_text(), placement
            )
        ) + self.LINE_MARKER
        implicit_placement = self.implicit_list_placement
        if implicit_placement.role == ImplicitListRole.ITEM:
            # An item of a list the original document sets without the markers
            # of markdown: indented in the list that encloses it, the lines that
            # follow a marker standing at the column where its text starts.
            line_prefix = (
                " "
                * (
                    implicit_placement.depth
                    * ImplicitListAnnotator.INDENTATION_PER_DEPTH
                )
                + self.LINE_MARKER
            )
            inside_prefix = (
                " " * implicit_placement.content_indentation + self.LINE_MARKER
            )
        # The texts of the sentences, cut where a marker stands on a line of
        # its own: segments[index + 1] follows the marker comments[index].
        segments: list[list[str]] = [[]]
        comments: list[str] = []
        for sublevel in self.get_sublevels_with_page_breaks():
            if isinstance(sublevel, PageBreak):
                if page_markers:
                    comments.append(sublevel.comment)
                    segments.append([])
                continue
            segments[-1].append(sublevel.text)
        if implicit_placement.added_marker and segments[0]:
            segments[0][0] = implicit_placement.added_marker + segments[0][0]
        maximum_line_length = getattr(
            self.hierarchical_toplevel, "maximum_line_length", None
        )
        suffix = NumberedListAnnotator.failure_suffix() if failed else ""
        wrapped_parts: list[str] = []
        for position, segment in enumerate(segments):
            is_last = position == len(segments) - 1
            # Two comments in a row (the note of a page left out of the text,
            # then the marker of the next page) enclose no sentence: no empty
            # line between them, it would end the paragraph.
            if segment or position == 0:
                wrapped_parts.append(
                    LineWrapper.wrap_sentences(
                        segment,
                        maximum_line_length,
                        line_prefix if position == 0 else inside_prefix,
                        suffix=suffix if is_last else "",
                    )
                )
            if not is_last:
                wrapped_parts.append(inside_prefix + comments[position])
        return "\n".join(wrapped_parts)


class BlockQuoteParagraph(Paragraph):
    """A paragraph that originated from a markdown blockquote (> …).

    It may also originate from a pdf document, as a block set apart from the
    running text (e.g. a pull quote). Such a block is detected by the
    ParagraphAndBlockquoteSplitter of the book's structural info.
    """

    # Each broken line must start with the blockquote marker (parsers that
    # work line by line do not know about "lazy continuation lines").
    LINE_MARKER = "> "

    def __init__(self, layout: PageLayout) -> None:
        Paragraph.__init__(self, layout)

    def to_markdown(
        self,
        md_file: MdUtils,
        dummy_level,
        page_markers: bool = False,
    ) -> None:
        sentences = self.get_sentences()
        if not sentences:
            self._logger.warning("Useless blockquote paragraph with no sentences.")
            return
        # (The marker of a page change stands outside of the blockquote.)
        md_file.new_paragraph(self._get_markdown_lines(page_markers))

    def get_markdown_text(self) -> str:
        return "> " + Paragraph.get_markdown_text(self)


class BoxParagraph(Paragraph):
    """A paragraph of a box: a text set apart from the running text of a page (a
    summary, a list of steps, a reminder), see the rule
    BoxIsATitledBlockInACaptionFont. It is read like any paragraph (merged across
    a page break like one) and written as one: being an object of its own is what
    lets a later rule drop or condense the boxes.
    """

    def __init__(self, layout: PageLayout) -> None:
        Paragraph.__init__(self, layout)


class CaptionParagraph(Paragraph):
    """The legend of a picture. It reads like a paragraph and is written as one,
    but it is no part of the running text: it is never merged with a paragraph
    and never taken for the first or the last paragraph of a page (see
    ParagraphMerger). It is cut out of the page by the TextExtractor, see the
    rule CaptionIsSetInACaptionFont.
    """

    def __init__(self, layout: PageLayout) -> None:
        Paragraph.__init__(self, layout)


class Table(Numbered, Parent):
    """A table of the original document, a leaf of the hierarchy (like a Sentence).

    Its cells are text: it is not broken into sentences. A table is cut out of
    the pages by the TableExtractor, following the declarations of the book's
    structural info.
    """

    # Markdown has no colspan: the cells that a spanning row leaves aside (and
    # the cells of the header row that the caption does not use) are filled
    # with this horizontal line.
    SEPARATOR_FILLER = "────────────────"

    _logger = logging.getLogger("pdf_to_markdown")

    def __init__(
        self,
        layout: PageLayout,
        name: str,
        caption: str | None,
        has_column_headings: bool,
        rows: list[list[str]],
    ) -> None:
        Numbered.__init__(self)
        Parent.__init__(self)
        self.name = name
        self.caption = caption
        self.has_column_headings = has_column_headings
        # A row is a list of cell texts. When the table has column headings
        # the first row is the one of the headings.
        self.rows = rows
        self.page_layout = layout
        # A table has no text of its own, refer to Paragraph.text.
        self.text = None
        # Set by the owning level when converting to markdown (a table lying
        # between two items of a numbered list belongs to the item above it)
        self.numbered_list_placement = NumberedListPlacement()

    def get_sentences(self) -> None:
        """A table has no sentences (this is for the callers walking paragraphs)."""
        return None

    def get_document_reference_long(self) -> str:
        page_reader = self.page_layout.reader_page_number if self.page_layout else "?"
        return f"Table {self.name!r} (page {page_reader})"

    def to_markdown(
        self,
        md_file: MdUtils,
        dummy_level,
        page_markers: bool = False,
    ) -> None:
        """Add this table to the given MdUtils object.

        The page break that precedes the table goes before it (never between its
        rows), indented like the table, see PageBreak.
        """
        if not self.rows:
            self._logger.warning(f"Useless table {self.name!r} with no rows.")
            return
        indentation = " " * self.numbered_list_placement.indentation
        if self.has_column_headings and self.caption:
            # A line above the table (not emphasized, which would trigger the
            # markdownlint rule MD036).
            md_file.new_paragraph(indentation + self.caption)
        md_file.new_paragraph(
            "\n".join(indentation + line for line in self.get_markdown_lines())
        )

    def get_markdown_lines(self) -> list[str]:
        column_count = max(len(row) for row in self.rows)
        if self.has_column_headings:
            header_row = self.rows[0]
            body_rows = self.rows[1:]
        else:
            # Markdown requires a header row: the caption takes that place.
            header_row = [self.caption or ""] + [self.SEPARATOR_FILLER] * (
                column_count - 1
            )
            body_rows = self.rows
        delimiter_row = ["---"] * column_count
        return [
            self._row_to_markdown(row, column_count)
            for row in [header_row, delimiter_row] + body_rows
        ]

    @classmethod
    def _row_to_markdown(cls, row: list[str], column_count: int) -> str:
        if row and isinstance(row[0], SpanningCellText):
            # A row spanning all the columns: markdown has no colspan, see
            # SEPARATOR_FILLER.
            row = ["**" + row[0] + "**"] + [cls.SEPARATOR_FILLER] * (column_count - 1)
        padded_row = row + [""] * (column_count - len(row))
        # An empty cell is a single whitespace between its pipes (markdownlint
        # rule MD060, compact style).
        formatted_cells = [
            " " + cell.replace("|", "\\|") + " " if cell else " " for cell in padded_row
        ]
        return "|" + "|".join(formatted_cells) + "|"


class PageBreak(Parent):
    """Where the document goes on to another page of the original document.

    A page break is a leaf of the hierarchy, like a Table, but it is
    no element of the document: it is not numbered and it holds no text. It is
    put in the document by the PageBreakInserter, once the document is built:
    - before a level, a paragraph or a table that is not on the page
      of what precedes it;
    - in the paragraph, before a sentence that is not on the page of the
      previous one (a sentence that a page break cuts belongs to the page where
      it starts).
    Hence the pages of the page breaks, in reading order, are those of the pages
    of the document, with no page twice and none going backwards.

    It is written in the markdown as a page marker (see PageMarker), when the
    page markers are asked for (see DocumentHierarchicalRoot.to_markdown). A page
    that the converter left out of the text has no element to stand before: its
    page break is a note telling what the converter did, in place of the marker.
    """

    def __init__(self, layout: PageLayout, note: str | None = None) -> None:
        Parent.__init__(self)
        self.page_layout = layout.__copy__()
        # For the page that the converter left out of the text (see the rule
        # IllustrationRepeatingBodyIsDropped): what it did, in place of the
        # marker of the page (see PageBreakInserter)
        self.note = note

    @property
    def comment(self) -> str:
        """The page marker, as an html comment (the converter note when the page
        was left out of the text)."""
        marker = PageMarker.from_layout(self.page_layout)
        if self.note is not None:
            return marker.to_note_comment(self.note)
        return marker.to_comment()

    def get_sentences(self) -> None:
        """A page break has no sentences (this is for the callers walking paragraphs)."""
        return None

    def to_markdown(
        self,
        md_file: MdUtils,
        dummy_level,
        page_markers: bool = False,
        following=None,
    ) -> None:
        """Add the page marker to the given MdUtils object, written the way what
        follows it needs, when the page markers are asked for.

        A page break within a paragraph is written by the paragraph itself (a
        line of its own, see Paragraph._get_markdown_lines). This one stands
        before the element that follows it:
        - a paragraph: the marker is a paragraph of its own, indented so that it
          does not end the numbered list that the paragraph belongs to (see
          NumberedListAnnotator.indentation_of_comment_before);
        - a table: indented like the table;
        - a level: like its header, whatever precedes it (a level ends with a
          newline): never two blank lines (markdownlint rule MD012).
        """
        if not page_markers:
            return
        if isinstance(following, Paragraph) and following.implicit_list_placement.tight:
            # Between two items of a list: on the next line, at the column of
            # the content of the item above, to which it belongs (a blank line
            # or a comment at the column of the items would end the list)
            indentation = " " * following.implicit_list_placement.comment_indentation
            md_file.write("\n" + indentation + self.comment)
        elif isinstance(following, Paragraph):
            indentation = NumberedListAnnotator.indentation_of_comment_before(
                following.get_markdown_text(), following.numbered_list_placement
            )
            md_file.new_paragraph(" " * indentation + self.comment)
        elif isinstance(following, Table):
            indentation = " " * following.numbered_list_placement.indentation
            md_file.new_paragraph(indentation + self.comment)
        else:
            DocumentHierarchicalLevel._write_after_blank_line(md_file, self.comment)


# The leaves that a paragraph holds directly, and those that a chapter (of any
# depth) and the document hold directly.
ParagraphLeaf = Sentence | PageBreak
ChapterLeaf = Table | PageBreak


class TopLevelChapter(DocumentHierarchicalLevel[T, ChapterLeaf]):
    """The chapter that is a direct child of the Document: the only level that owns
    pages (the original pages of the document constituting it, that are broken
    into its sublevels).

    The type parameter T is what it holds: Paragraph for a book whose chapters
    hold paragraphs (T = Paragraph), a Paragraph and/or a MesoChapter for a book
    that has sub-chapters (see StructuralInfoBase.level_names).
    """

    depth = 1

    def __init__(self, name: str, label: str = "Chapter") -> None:
        DocumentHierarchicalLevel.__init__(self, name)
        # How the book calls this level (e.g. "Chapter"), for the references
        self.label = label
        # The original pages of the document constituting this chapter
        self.pages: list[str] = list()

    def add_page(self, page) -> None:
        if not self.pages:
            self.page_layout = page.page_layout
        self.pages.append(page)

    def get_text_with_layout(self) -> list:
        return self.pages

    def get_document_reference_long(self) -> str:
        """A reference within the document for human consumption."""
        return self._get_document_reference_long_of_owned_level(
            self.label + " " + str(self._number)
        )

    def describe(self) -> str:
        return f"{self.label} {self.name!r} (depth {self.depth})"

    add_chapter = DocumentHierarchicalLevel.add_sublevel
    remove_chapter = DocumentHierarchicalLevel.remove_sublevel
    get_chapters = DocumentHierarchicalLevel.get_sublevels
    renumber_chapters = DocumentHierarchicalLevel.renumber_sublevels


class MesoChapter(DocumentHierarchicalLevel[T, ChapterLeaf]):
    """A chapter that stands between the top level chapter and the paragraphs
    (a sub-chapter, a section...): it owns no page, its text is its own.

    The depth is the one of the level in the hierarchy of the book (see
    StructuralInfoBase.level_names): 1 is the top level chapter, hence a meso
    chapter has a depth of 2 or more. The type parameter T is what it holds: a
    Paragraph and/or another MesoChapter.
    """

    def __init__(self, name: str, depth: int = 2, label: str = "SubChapter") -> None:
        DocumentHierarchicalLevel.__init__(self, name)
        self.depth = depth
        # How the book calls this level (e.g. "SubChapter"), for the references
        self.label = label

    def get_document_reference_long(self) -> str:
        """A reference within the document for human consumption."""
        return self._get_document_reference_long_of_owned_level(
            self.label + " " + str(self._number)
        )

    def describe(self) -> str:
        return f"{self.label} {self.name!r} (depth {self.depth})"

    add_chapter = DocumentHierarchicalLevel.add_sublevel
    remove_chapter = DocumentHierarchicalLevel.remove_sublevel
    get_chapters = DocumentHierarchicalLevel.get_sublevels
    renumber_chapters = DocumentHierarchicalLevel.renumber_sublevels


class PublicationInfo:
    """Publication metadata supplied by the doc-steward, separate from parsing rules."""

    def __init__(
        self, doc_name: str, author: str | None = None, isbn: str | None = None
    ) -> None:
        self.doc_name = doc_name
        self.author = author
        self.isbn = isbn


class DocumentHierarchicalRoot:
    """
    A list of Chapters.
    """

    _logger = logging.getLogger("pdf_to_markdown")

    def __init__(
        self, title, publication_info: "PublicationInfo | None" = None
    ) -> None:
        self.title = title
        self.publication_info = publication_info
        # See NumberedListAnnotator (set from the structural information)
        self.numbered_list_heuristics_enabled = True
        # See ImplicitListAnnotator (set from the structural information)
        self.implicit_list_declarations = ()
        self.list_item_marker_patterns = ()
        # The fonts of the pages (see PageFontRegistry), None when not kept
        self.page_fonts = None
        self.list_item_fonts = ()
        # See LineWrapper (None: the lines of the paragraphs are never broken)
        self.maximum_line_length = None
        # Whether the layouts of the levels hold real pages (False for a
        # document read from a markdown, see MarkdownToDocument): the page
        # markers are then not written unless explicitly asked for.
        self.knows_pages = True

    def get_title(self) -> str:
        return self.title

    def get_chapter_name(self, page_number):
        chapter = self.get_first_sublevel_of_given_page(page_number)
        if chapter:
            return chapter.name
        self._logger.warning(f"chapter with page number {page_number} not found.")
        return None

    def to_markdown(
        self,
        filepath: str,
        page_markers: bool | None = None,
    ) -> None:
        """
        Generate a markdown file representing the document.

        :param page_markers: write the page markers (see PageMarker) of the page
            breaks of the document (see PageBreak), where the page changes. None
            leaves the choice to the debug comments (see DebugComments), and to
            whether the document knows its pages. Meant for the documents
            extracted from a pdf: the pages of the other ones are not known (and
            have no page break).
        """
        md_file = MdUtils(
            file_name=filepath, title=self.title, title_header_style="atx"
        )
        if page_markers is None:
            page_markers = DebugComments.enabled() and self.knows_pages
        DocumentHierarchicalLevel.write_sublevels_to_markdown(
            md_file, self.get_chapters_with_page_breaks() or [], 2, page_markers
        )
        # Appending a "table a content" makes the Markdown to Pdf conversion
        # fail. This is because (well inquire on that) converting the table of
        # contents requires converting markdown links (things of the form
        # "[some name](#some-name-tag)") and resolving them, when they
        # do not exist in the text:
        #    md_file.new_table_of_contents(table_title="Contents", depth=2)
        md_file.create_md_file()


class Document(
    DocumentHierarchicalRoot, DocumentHierarchicalLevel[TopLevelChapter, ChapterLeaf]
):
    """A document whose chapters are TopLevelChapters, whatever the depth of the
    hierarchy of the book (see StructuralInfoBase.level_names)."""

    DOCUMENT_LEVEL_NAME = "Document"

    def __init__(
        self, title: str, publication_info: "PublicationInfo | None" = None
    ) -> None:
        DocumentHierarchicalRoot.__init__(self, title, publication_info)
        DocumentHierarchicalLevel.__init__(self, self.DOCUMENT_LEVEL_NAME)

    add_chapter = DocumentHierarchicalLevel.add_sublevel
    get_chapters = DocumentHierarchicalLevel.get_sublevels
    get_chapters_with_page_breaks = (
        DocumentHierarchicalLevel.get_sublevels_with_page_breaks
    )
