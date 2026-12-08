import re
from typing import ClassVar

from .FontBlockFinder import FontBlockFinder
from .PageFirstLineIndentation import PageFirstLineIndentation


class PageTopLinesRegistry:
    """Keeps the first lines of the layout text of the pages, with their leading
    whitespaces, until the document is built.

    The text that reaches the paragraphs has lost the indentation of the first
    line of each page (see TextExtractor). Where a rule needs it (the rule
    IndentedTailStartsParagraph), the TextExtractor keeps the top lines of each
    page before the leading whitespace is stripped, and ParagraphMerger asks
    for the indentation of the line where the tail starts.
    """

    # The lines of the top of a page where the tail is looked for (a running
    # header or a title may stand above it)
    MAXIMUM_LINES_LOOKED_AT = 14
    # How many letters of the tail identify its line
    LETTERS_TO_MATCH = 10
    # A line shorter than that (in letters) is not taken for the start of a tail
    MINIMUM_LETTERS_OF_A_SHORT_LINE = 4
    # The start of a line opening a numbered item ("11. A sense-percept...")
    NUMBERED_ITEM_START: ClassVar[re.Pattern] = re.compile(r"^\s*\d+\.\s")

    def __init__(self) -> None:
        self._top_lines: dict[int, list[str]] = {}

    def add(self, page_number: int, page_text: str) -> None:
        """Keeps the first non-empty lines of the text of a page, as they are
        (the one line below the lines looked at is kept too: it is the second
        line of a paragraph that starts on the last line looked at)."""
        lines = [line.rstrip() for line in page_text.split("\n") if line.strip()]
        self._top_lines[page_number] = lines[: self.MAXIMUM_LINES_LOOKED_AT + 1]

    def get(self, page_number: int) -> list[str]:
        return self._top_lines.get(page_number, [])

    @staticmethod
    def _leading_spaces(line: str) -> int:
        return len(line) - len(line.lstrip(" "))

    def first_line_indentation(
        self, page_number: int, tail_text: str
    ) -> PageFirstLineIndentation:
        """The indentation of the line of the page where the tail starts, against
        the line below it: UNKNOWN when the page was not kept, when no line of
        its top starts like the tail, or when that line has no line below it."""
        lines = self.get(page_number)
        wanted_letters = FontBlockFinder.letters_of(tail_text)[: self.LETTERS_TO_MATCH]
        if not wanted_letters:
            return PageFirstLineIndentation.unknown()
        for index, line in enumerate(lines[: self.MAXIMUM_LINES_LOOKED_AT]):
            line_letters = FontBlockFinder.letters_of(line)
            starts_like_the_tail = line_letters.startswith(wanted_letters) or (
                len(line_letters) >= self.MINIMUM_LETTERS_OF_A_SHORT_LINE
                and wanted_letters.startswith(line_letters)
            )
            if not starts_like_the_tail:
                continue
            if index + 1 >= len(lines):
                return PageFirstLineIndentation.unknown()
            second_line = lines[index + 1]
            # A line below that opens a numbered item (an endnote) is no line of
            # the paragraph of the first line: the first line is then the last
            # wrapped line of the item above (a hanging indent), not the start
            # of a paragraph.
            if self.NUMBERED_ITEM_START.match(second_line):
                return PageFirstLineIndentation.unknown()
            return PageFirstLineIndentation.of_lines(
                self._leading_spaces(line), self._leading_spaces(second_line)
            )
        return PageFirstLineIndentation.unknown()
