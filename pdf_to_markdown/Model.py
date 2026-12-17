from abc import ABC
from typing import Generic, TypeVar
import nltk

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
from .NumberedListAnnotator import NumberedListPlacement
from .ImplicitListAnnotator import ImplicitListPlacement
from .ConversionSettings import ConversionSettings
from .DroppedFootnoteMark import DroppedFootnoteMark
from .LineWrapper import LineWrapper
from .PageLayout import PageLayout
from .PageMarker import PageMarker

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

    @property
    def conversion_settings(self) -> ConversionSettings:
        """The settings of the document that this element belongs to; the
        defaults when it is not part of a document (a level built alone)."""
        toplevel = self.hierarchical_toplevel
        if isinstance(toplevel, DocumentHierarchicalRoot):
            return toplevel.settings
        return ConversionSettings()


class Sentence(Numbered, Parent):
    """
    A sentence _has_ a Layout (a page identifier for the reader to retrieve it)
    """

    def __init__(
        self,
        text: str,
        layout: PageLayout,
        line_end_after_words: frozenset[int] = frozenset(),
    ) -> None:
        self.text = text
        self.page_layout = layout.__copy__()
        # The indexes of the words (as str.split() counts them in the text) that
        # a line end of the printed text follows, kept only for a book that holds
        # the rule VerseLineEndsAreKept: the text itself is folded on one line.
        self.line_end_after_words = line_end_after_words
        # The footnote marks that the rule FootnoteMarkIsDropped dropped from the
        # text of the sentence, each as (the number of words that precede it in
        # the text, what it said). They are written as html comments when the
        # debug comments are on (see DroppedFootnoteMarkPlacer).
        self.dropped_footnote_marks: tuple[tuple[int, str], ...] = ()

    def append(self, other: "Sentence") -> None:
        """
        Append text to the current sentence.
        """
        words_before = len(self.text.split())
        self.text += " " + other.text
        self.line_end_after_words |= frozenset(
            words_before + word for word in other.line_end_after_words
        )
        self.dropped_footnote_marks += tuple(
            (words_before + word_count, label)
            for word_count, label in other.dropped_footnote_marks
        )

    def words_with_notes(self) -> list[str]:
        """The words of the text (as str.split(" ") cuts them), the comment of each
        footnote mark dropped (see DroppedFootnoteMark.comment_of) written after
        the word it follows, glued to it, or before the first word. The count of
        the words is that of the text: the indexes of the words are unchanged."""
        words = self.text.split(" ")
        for word_count, label in self.dropped_footnote_marks:
            comment = LineWrapper.unbreakable(DroppedFootnoteMark.comment_of(label))
            if word_count <= 0:
                words[0] = comment + LineWrapper.unbreakable(" ") + words[0]
            else:
                last_word = min(word_count, len(words)) - 1
                words[last_word] += LineWrapper.unbreakable(" ") + comment
        return words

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

    def implicit_list_entries(self) -> "list[tuple | None]":
        """What the ImplicitListAnnotator is told about each sublevel: the (text,
        page number, is one printed line) of a paragraph, None for a sublevel that
        is not one."""
        return [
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
            for sublevel in self.get_sublevels()
        ]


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

    def get_markdown_text(self) -> str:
        """The text of the paragraph, as written in markdown (no list role)."""
        return " ".join([sentence.text for sentence in self.get_sentences()])

    # What every line of the paragraph starts with (e.g. "> " of a blockquote)
    LINE_MARKER = ""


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
    page markers are asked for (see Document.to_markdown). A page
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


# The leaves that a paragraph holds directly, and those that a chapter (of any
# depth) and the document hold directly.
ParagraphLeaf = Sentence | PageBreak
ChapterLeaf = Table | PageBreak


class ChapterLevel(DocumentHierarchicalLevel[T, ChapterLeaf]):
    """What the levels that are chapters (TopLevelChapter, MesoChapter) share: the
    label that the book gives to the level, its depth in the hierarchy of the
    book and what the messages and the references call it."""

    label: str
    depth: int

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


class TopLevelChapter(ChapterLevel[T]):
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


class MesoChapter(ChapterLevel[T]):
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
        # What the conversion tells the model (set by ConverterBase)
        self.settings = ConversionSettings()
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
