import re

from ..AlignedLine import AlignedLine
from ..AlignedPage import AlignedPage
from ..DroppedFootnoteMark import DroppedFootnoteMark
from ..GeometryDeclaration import GeometryDeclaration
from ..Span import SpanRole
from .TypoRuleForGeometry import TypoRuleForGeometry


class FootnoteMarkIsDropped(TypoRuleForGeometry):
    """The raised marks of the text are the footnote references of the book, and
    they are dropped from the text: "mindfulness.3 This is" reads "mindfulness.
    This is".

    The geometry layer finds the raised marks from the sizes that the document
    declares (StructuralInfoBase.geometry: raised_mark_sizes_in_tenths and
    raised_mark_maximum_offset, or, when the size of the references is shared by
    other text, their style with a raised_mark_minimum_offset: the digits of that
    style that sit raised). That a mark is a footnote reference is the
    belief that this rule states. The digits stay glued to the word otherwise, as
    the pdf extraction leaves them ("Abhidhamma1 section"), and a sentence that a
    reference glues to the next one is cut where the reader cuts it once the
    reference is gone: the numbering of the sentences of a book that holds the
    rule may move, so it is a decision of its steward.

    Boundary: only the text of the spans that the geometry flags as raised marks
    is dropped, and only on a line whose letters are those of its spans (a line
    that the alignment took from several geometry lines in another order is left
    as it is). The footnotes at the bottom of the pages are no part of this rule
    (see the Sanitizer of the document).

    The marks that are dropped are recorded (dropped_marks) with the letters around
    them, so that the markdown written with the debug comments (see
    DebugComments) tells where each one stood (see DroppedFootnoteMarkPlacer).

    Action site: TextExtractor.extract_all.
    Trap: a rule that holds without any declared raised mark size: nothing is
    dropped.
    """

    WHITESPACE = re.compile(r"\s+")

    def apply_to_page(
        self,
        page_text: str,
        aligned_page: AlignedPage,
        geometry_declaration: GeometryDeclaration,
    ) -> str:
        return "\n".join(self._lines_without_marks(page_text, aligned_page))

    def dropped_marks(
        self, page_number: int, page_text: str, aligned_page: AlignedPage
    ) -> list[DroppedFootnoteMark]:
        """The marks that apply_to_page drops from the text of the page, in
        reading order, each with the letters of the text around it."""
        lines = page_text.split("\n")
        kept_lines = self._lines_without_marks(page_text, aligned_page)
        letters_of_the_page = DroppedFootnoteMark.letters_of("\n".join(kept_lines))
        context = DroppedFootnoteMark.CONTEXT_LETTERS
        records: list[DroppedFootnoteMark] = []
        letters_before_the_line = 0
        marks_of_lines = {
            aligned_line.line_index: self._mark_ranges(aligned_line)
            for aligned_line in aligned_page.lines
        }
        for line_index, line in enumerate(lines):
            marks = self._merged(marks_of_lines.get(line_index, []))
            for text_before, label in self._labelled_marks(line, marks):
                offset = letters_before_the_line + len(
                    DroppedFootnoteMark.letters_of(text_before)
                )
                records.append(
                    DroppedFootnoteMark(
                        page_number,
                        label,
                        letters_of_the_page[max(0, offset - context) : offset],
                        letters_of_the_page[offset : offset + context],
                    )
                )
            letters_before_the_line += len(
                DroppedFootnoteMark.letters_of(kept_lines[line_index])
            )
        return records

    def _lines_without_marks(
        self, page_text: str, aligned_page: AlignedPage
    ) -> list[str]:
        lines = page_text.split("\n")
        for aligned_line in aligned_page.lines:
            marks = self._mark_ranges(aligned_line)
            if marks:
                lines[aligned_line.line_index] = self._without(
                    lines[aligned_line.line_index], marks
                )
        return lines

    @staticmethod
    def _merged(marks: list[range]) -> list[range]:
        """The marks, those that touch (the digits of "12" set in two spans) being
        one."""
        merged: list[range] = []
        for mark in marks:
            if merged and mark.start == merged[-1].stop:
                merged[-1] = range(merged[-1].start, mark.stop)
            else:
                merged.append(mark)
        return merged

    @staticmethod
    def _labelled_marks(line: str, marks: list[range]) -> list[tuple[str, str]]:
        """Each mark of the line as (the text of the line that precedes it, once
        the marks are dropped; what the mark says)."""
        labelled: list[tuple[str, str]] = []
        kept: list[str] = []
        letter_index = 0
        for character in line:
            if character.isspace():
                kept.append(character)
                continue
            mark = next((mark for mark in marks if letter_index in mark), None)
            if mark is None:
                kept.append(character)
            elif letter_index == mark.start:
                labelled.append(("".join(kept), character))
            else:
                text_before, label = labelled[-1]
                labelled[-1] = (text_before, label + character)
            letter_index += 1
        return labelled

    def _mark_ranges(self, aligned_line: AlignedLine) -> list[range]:
        """Where the marks stand among the letters of the line (whitespace left
        out), empty when the spans do not read the line."""
        letters_of_the_line = self.WHITESPACE.sub("", aligned_line.text)
        marks: list[range] = []
        offset = 0
        for span in aligned_line.spans:
            letters = self.WHITESPACE.sub("", span.text)
            if span.role is SpanRole.RAISED_MARK and letters:
                marks.append(range(offset, offset + len(letters)))
            offset += len(letters)
        spans_read = "".join(
            self.WHITESPACE.sub("", span.text) for span in aligned_line.spans
        )
        return marks if spans_read == letters_of_the_line else []

    def _without(self, line: str, marks: list[range]) -> str:
        kept: list[str] = []
        letter_index = 0
        for character in line:
            if character.isspace():
                kept.append(character)
                continue
            if not any(letter_index in mark for mark in marks):
                kept.append(character)
            letter_index += 1
        return "".join(kept)
