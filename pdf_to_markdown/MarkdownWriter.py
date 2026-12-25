import logging
import re

from mdutils.mdutils import MdUtils

from .DroppedFootnoteMark import DroppedFootnoteMark
from .Errors import ConverterError
from .ImplicitListAnnotator import ImplicitListAnnotator
from .ImplicitListPlacement import ImplicitListRole
from .LineWrapper import LineWrapper
from .Model import (
    BlockQuoteParagraph,
    ChapterLevel,
    Paragraph,
    Table,
)
from .NumberedListAnnotator import NumberedListAnnotator
from .NumberedListPlacement import NumberedListRole
from .PagePlan import PageComment, PagePlan
from .ReferenceComment import ReferenceComment
from .TableRegistry import SpanningCellText
from .typo_rules import VerseLineEndsAreKept


class MarkdownWriter:
    """Add the elements of a document (levels, paragraphs and tables, with the
    comments of its pages) to a MdUtils object, in the markdown form.

    The model holds the document, this class writes it: the lists must have been
    annotated first (see ListAnnotationPass).

    It writes every comment of the converter (the annotated markdown, see
    OutputProfile): the page markers and the notes of the page plan (see PagePlan,
    PageMarker), where the rule FootnoteMarkIsDropped dropped a footnote mark the
    comment that tells it (see DroppedFootnoteMark.comment_of), the note of a
    numbered list that failed and the markdownlint guards. The markdown of the
    other profiles is made from it (see OutputProfile.strip), so that the
    three differ by comments only, and the layout of a comment never depends on
    which comments are kept.
    """

    # Trailing punctuation characters that markdownlint rule MD026 rejects in
    # a header (the rule's default set, which notably excludes '?').
    HEADER_TRAILING_PUNCTUATION = ".,;:!。，；：！"
    MARKDOWNLINT_DISABLE_MD026 = "<!-- markdownlint-disable-line MD026 -->"

    # Markdown has no colspan: the cells that a spanning row leaves aside (and
    # the cells of the header row that the caption does not use) are filled
    # with this horizontal line.
    SEPARATOR_FILLER = "────────────────"

    _logger = logging.getLogger("pdf_to_markdown")

    def __init__(
        self,
        md_file: MdUtils,
        maximum_line_length: int | None = None,
        page_plan: PagePlan | None = None,
    ) -> None:
        self._md_file = md_file
        # Where the comments of the pages stand (see PagePlacer)
        self._page_plan = page_plan or PagePlan()
        # See LineWrapper (None: the lines of the paragraphs are never broken)
        self._maximum_line_length = maximum_line_length

    @classmethod
    def get_header_line(cls, name: str, level: int) -> str:
        """The (atx) markdown header of the given name, at the given level."""
        header = "#" * level + " " + name
        if name.endswith(tuple(cls.HEADER_TRAILING_PUNCTUATION)):
            # The punctuation legitimately comes from the original document:
            # silence markdownlint (MD026) for this very line only.
            header += cls.MARKDOWNLINT_DISABLE_MD026
        return header

    def _page_comments_before(self, container, index: int) -> list[PageComment]:
        """The comments of the page plan that stand before the element of the
        container at the index (after its last element for the index of its
        number of elements)."""
        return self._page_plan.before(container, index)

    def write_sublevels(self, sublevels: list, level, container=None) -> None:
        """Add the sublevels (levels and leaves) to the MdUtils object, in order,
        with the comments of the page plan that stand between them, those of the
        container that holds the sublevels (None: no comment). A page comment is
        written in the way the element that follows it needs (see
        write_page_comment)."""
        # Whether the comment written last is the one of a page: the comments in
        # a row stand on consecutive lines, as within a paragraph
        previous_is_a_comment = False
        for index in range(len(sublevels) + 1):
            sublevel = sublevels[index] if index < len(sublevels) else None
            page_comments = self._page_comments_before(container, index)
            for position, page_comment in enumerate(page_comments):
                following = (
                    page_comments[position + 1]
                    if position + 1 < len(page_comments)
                    else sublevel
                )
                self.write_page_comment(page_comment, following, previous_is_a_comment)
                previous_is_a_comment = True
            if sublevel is None:
                continue
            previous_is_a_comment = False
            if isinstance(sublevel, ChapterLevel):
                self.write_level(sublevel, level)
            elif isinstance(sublevel, BlockQuoteParagraph):
                self.write_blockquote(sublevel)
            elif isinstance(sublevel, Paragraph):
                self.write_paragraph(sublevel)
            elif isinstance(sublevel, Table):
                self.write_table(sublevel)
            else:
                raise ConverterError(
                    f"No markdown for a {type(sublevel).__name__} within a level."
                )

    def write_level(self, level_to_write: ChapterLevel, level) -> None:
        """Add the header of a chapter (of any depth) then its sublevels."""
        if not level_to_write.name:
            raise ConverterError("No name for markdown conversion.")
        # MdUtils.new_header() ends with a newline and MdUtils.new_paragraph()
        # starts with two newlines: a header followed by a paragraph would thus
        # get two blank lines instead of one. Hence we write the (atx) header
        # ourselves, without its trailing newline.
        header = self.get_header_line(level_to_write.name, level)
        if level_to_write.reference is not None:
            header += " " + ReferenceComment.of(level_to_write.reference)
        self._write_after_blank_line(header)
        if level_to_write.get_sublevels() and not isinstance(
            level_to_write.get_sublevels()[0], (Paragraph, Table)
        ):
            # A sub header (unlike a paragraph) does not start with a blank
            # line of its own: provide the blank line separating the headers.
            self._md_file.write("\n")
        if level_to_write.sublevels:
            self.write_sublevels(
                level_to_write.get_sublevels(), level + 1, level_to_write
            )
        self._end_with_a_newline()

    def write_paragraph(self, paragraph: Paragraph) -> None:
        """Add the paragraph's content. The sentences are written, not the
        sublevels.

        The page comment that precedes the paragraph is written by the owning
        level (see write_sublevels), those within the paragraph by
        paragraph_lines.
        """
        sentences = paragraph.get_sentences()
        if not sentences:
            self._logger.warning("Useless paragraph with no sentences.")
            self._logger.warning("Optimisation inquiry required.")
            return
        # Note: we can not delegate the markdown generation to
        # Sentence.to_markdown() since we would have to use md_file.new_line()
        # which (as expected) adds an unwanted mandatory line break
        if paragraph.implicit_list_placement.tight:
            # The item of a list follows the item above it on the next line
            # (a blank line would turn a tight list into a loose one)
            self._md_file.write("\n" + self.paragraph_lines(paragraph))
        else:
            self._md_file.new_paragraph(self.paragraph_lines(paragraph))

    def write_blockquote(self, paragraph: BlockQuoteParagraph) -> None:
        sentences = paragraph.get_sentences()
        if not sentences:
            self._logger.warning("Useless blockquote paragraph with no sentences.")
            return
        # (The marker of a page change stands outside of the blockquote.)
        self._md_file.new_paragraph(self.paragraph_lines(paragraph))

    def paragraph_lines(self, paragraph: Paragraph) -> str:
        """The paragraph as emitted: list role applied, then lines broken.

        The lines are broken last, once the numbered list role is known (it
        provides the indentation of the lines and an optional trailing note),
        at the end of sentences when possible (see LineWrapper). Lines are
        only separated by a single newline: no new paragraph is introduced.

        A page comment between two sentences (see PagePlan) is, when the page
        markers are asked for, a line of its own, between the two sentences.
        """
        placement = paragraph.numbered_list_placement
        failed = placement.role == NumberedListRole.FAILED
        line_prefix = (
            "" if failed else " " * placement.indentation
        ) + paragraph.LINE_MARKER
        # What the lines after a marker on a line of its own start with
        inside_prefix = (
            ""
            if failed
            else " "
            * NumberedListAnnotator.indentation_inside(
                paragraph.get_markdown_text(), placement
            )
        ) + paragraph.LINE_MARKER
        implicit_placement = paragraph.implicit_list_placement
        if implicit_placement.role == ImplicitListRole.ITEM and not (
            implicit_placement.lettered
        ):
            # An item of a list the original document sets without the markers
            # of markdown: indented in the list that encloses it, the lines that
            # follow a marker standing at the column where its text starts.
            line_prefix = (
                " "
                * (
                    implicit_placement.depth
                    * ImplicitListAnnotator.INDENTATION_PER_DEPTH
                )
                + paragraph.LINE_MARKER
            )
            inside_prefix = (
                " " * implicit_placement.content_indentation + paragraph.LINE_MARKER
            )
        # The texts of the sentences, cut where a marker stands on a line of
        # its own: segments[index + 1] follows the marker comments[index].
        segments: list[list[str]] = [[]]
        comments: list[str] = []
        for index, sentence in enumerate(paragraph.get_sentences()):
            for page_comment in self._page_comments_before(paragraph, index):
                comments.append(page_comment.comment)
                segments.append([])
            segments[-1].append(self._text_of(sentence))
        if any(sentence.line_end_after_words for sentence in paragraph.get_sentences()):
            return self._verse_lines(
                paragraph, line_prefix, inside_prefix, placement, failed
            )
        if implicit_placement.added_marker and segments[0]:
            segments[0][0] = implicit_placement.added_marker + segments[0][0]
        if implicit_placement.marker_rewrite and segments[0]:
            # The marker of the item is written in the form that its declaration
            # gives ("1) text" is written "1. text")
            pattern, replacement = implicit_placement.marker_rewrite
            segments[0][0] = re.sub(pattern, replacement, segments[0][0], count=1)
        if placement.letter_number and segments[0]:
            # The letter of a lettered item is written as a number
            # (The letter may be a sentence of its own: no space then, the
            # sentences are joined with one)
            rest = LineWrapper.lstrip(segments[0][0][2:])
            segments[0][0] = f"{placement.letter_number}." + (
                " " + rest if rest else ""
            )
        maximum_line_length = self._maximum_line_length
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

    @staticmethod
    def words_with_notes(sentence) -> list[str]:
        """The words of the text of the sentence (as str.split(" ") cuts them), the
        comment of each footnote mark dropped (see DroppedFootnoteMark.comment_of)
        written after the word it follows, glued to it, or before the first word,
        then the comment of the reference of the sentence (when it has one), glued
        to its last word. The count of the words is that of the text: the indexes
        of the words are unchanged."""
        words = sentence.text.split(" ")
        for word_count, label in sentence.dropped_footnote_marks:
            comment = LineWrapper.unbreakable(DroppedFootnoteMark.comment_of(label))
            if word_count <= 0:
                words[0] = comment + LineWrapper.unbreakable(" ") + words[0]
            else:
                last_word = min(word_count, len(words)) - 1
                words[last_word] += LineWrapper.unbreakable(" ") + comment
        if sentence.reference is not None:
            words[-1] += LineWrapper.unbreakable(
                " " + ReferenceComment.of(sentence.reference)
            )
        return words

    def _text_of(self, sentence) -> str:
        """The text of the sentence as it is written: with the comments of the
        footnote marks that were dropped from it when the page markers are asked
        for (see words_with_notes)."""
        return " ".join(self.words_with_notes(sentence))

    def _verse_lines(
        self,
        paragraph: Paragraph,
        line_prefix: str,
        inside_prefix: str,
        placement,
        failed: bool,
    ) -> str:
        """The paragraph written with the line ends of the printed text (rule
        VerseLineEndsAreKept): one line per printed line, every line but the last
        of a stretch ending with a markdown hard break (two spaces), the lines
        that follow the first one starting with inside_prefix, at the column where
        the text of the item starts. The lines are never wrapped to a maximum line
        length. A page marker stays a line of its own (without a hard break
        before it), the stretches on each side being written the same way.
        """
        stretches: list[list[list[str]]] = [[[]]]
        comments: list[str] = []
        for index, sentence in enumerate(paragraph.get_sentences()):
            for page_comment in self._page_comments_before(paragraph, index):
                comments.append(page_comment.comment)
                stretches.append([[]])
            words = self.words_with_notes(sentence)
            for word_index, word in enumerate(words):
                stretches[-1][-1].append(word)
                if word_index in sentence.line_end_after_words:
                    stretches[-1].append([])
        written_stretches: list[list[str]] = [
            [" ".join(words) for words in stretch if words] for stretch in stretches
        ]
        implicit_placement = paragraph.implicit_list_placement
        if implicit_placement.added_marker and written_stretches[0]:
            written_stretches[0][0] = (
                implicit_placement.added_marker + written_stretches[0][0]
            )
        if placement.letter_number and written_stretches[0]:
            rest = LineWrapper.lstrip(written_stretches[0][0][2:])
            written_stretches[0][0] = f"{placement.letter_number}." + (
                " " + rest if rest else ""
            )
        suffix = NumberedListAnnotator.failure_suffix() if failed else ""
        wrapped_parts: list[str] = []
        for position, lines in enumerate(written_stretches):
            is_last = position == len(written_stretches) - 1
            if lines or position == 0:
                prefixed = [
                    (line_prefix if position == 0 and index == 0 else inside_prefix)
                    + line
                    for index, line in enumerate(lines)
                ] or [line_prefix]
                body = (VerseLineEndsAreKept.HARD_BREAK + "\n").join(prefixed)
                wrapped_parts.append(body + (suffix if is_last else ""))
            if not is_last:
                wrapped_parts.append(inside_prefix + comments[position])
        self._logger.debug(
            "Verse paragraph written with %d line ends.",
            sum(len(lines) - 1 for lines in written_stretches if lines),
        )
        return LineWrapper.breakable("\n".join(wrapped_parts))

    def write_table(self, table: Table) -> None:
        """Add the table.

        The page comment that precedes the table goes before it (never between its
        rows), indented like the table, see write_page_comment.
        """
        if not table.rows:
            self._logger.warning(f"Useless table {table.name!r} with no rows.")
            return
        indentation = " " * table.numbered_list_placement.indentation
        if table.reference is not None:
            self._md_file.new_paragraph(
                indentation + ReferenceComment.of(table.reference)
            )
        if table.has_column_headings and table.caption:
            # A line above the table (not emphasized, which would trigger the
            # markdownlint rule MD036).
            self._md_file.new_paragraph(indentation + table.caption)
        self._md_file.new_paragraph(
            "\n".join(indentation + line for line in self.table_lines(table))
        )

    def table_lines(self, table: Table) -> list[str]:
        column_count = max(len(row) for row in table.rows)
        if table.has_column_headings:
            header_row = table.rows[0]
            body_rows = table.rows[1:]
        else:
            # Markdown requires a header row: the caption takes that place.
            header_row = [table.caption or ""] + [self.SEPARATOR_FILLER] * (
                column_count - 1
            )
            body_rows = table.rows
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

    def write_page_comment(
        self,
        page_comment: PageComment,
        following=None,
        after_a_comment: bool = False,
    ) -> None:
        """Add the page marker, written the way what follows it needs, when the
        page markers are asked for.

        Comments in a row (the note of a page left out of the text, then the
        marker of the next page, then the note of what was dropped from it) stand
        on consecutive lines, as they do within a paragraph: an empty line
        between them would be of no use (*after_a_comment*).

        A page comment within a paragraph is written by the paragraph itself (a
        line of its own, see paragraph_lines). This one stands before the
        element that follows it:
        - a paragraph: the marker is a paragraph of its own, indented so that it
          does not end the numbered list that the paragraph belongs to (see
          NumberedListAnnotator.indentation_of_comment_before);
        - a table: indented like the table;
        - a level: like its header, whatever precedes it (a level ends with a
          newline): never two blank lines (markdownlint rule MD012).
        """
        tight = (
            isinstance(following, Paragraph) and following.implicit_list_placement.tight
        )
        if tight:
            # Between two items of a list: on the next line, at the column of
            # the content of the item above, to which it belongs (a blank line
            # or a comment at the column of the items would end the list)
            indentation = " " * following.implicit_list_placement.comment_indentation
        elif isinstance(following, Paragraph):
            indentation = " " * NumberedListAnnotator.indentation_of_comment_before(
                following.get_markdown_text(), following.numbered_list_placement
            )
        elif isinstance(following, Table):
            indentation = " " * following.numbered_list_placement.indentation
        else:
            indentation = ""
        if tight or after_a_comment:
            self._md_file.write("\n" + indentation + page_comment.comment)
        elif isinstance(following, (Paragraph, Table)):
            self._md_file.new_paragraph(indentation + page_comment.comment)
        else:
            self._write_after_blank_line(page_comment.comment)

    def _end_with_a_newline(self) -> None:
        """A level ends with a newline, but the text never ends with more than a
        blank line: the levels that end together (the last section of the last
        sub-chapter of a chapter) must not stack their newlines (markdownlint rule
        MD012)."""
        previous_text = self._md_file.file_data_text
        trailing_newlines = len(previous_text) - len(previous_text.rstrip("\n"))
        if trailing_newlines < 2:
            self._md_file.new_line()

    def _write_after_blank_line(self, text: str) -> None:
        """Write the text on a line of its own, after one blank line."""
        # markdownlint rule MD022 requires a blank line before a header, that
        # is two newlines. What precedes depends on the previous sibling: a
        # paragraph does not end with a newline (MdUtils.new_paragraph()
        # starts with two newlines, but does not end with any) whereas a
        # level ends with a newline.
        previous_text = self._md_file.file_data_text
        trailing_newlines = len(previous_text) - len(previous_text.rstrip("\n"))
        missing_newlines = 1 if not previous_text else max(0, 2 - trailing_newlines)
        self._md_file.write("\n" * missing_newlines + text)
