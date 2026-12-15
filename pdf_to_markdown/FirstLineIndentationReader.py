import re
from typing import ClassVar

from .AlignedLine import AlignedLine
from .FontBlockFinder import FontBlockFinder
from .PageFirstLineIndentation import PageFirstLineIndentation
from .PageGeometryRegistry import PageGeometryRegistry
from .Span import SpanRole
from .StructuralInfoBase import StructuralInfoBase


class FirstLineIndentationReader:
    """Reads, from the geometry of a page, the indentation of the line where a tail
    starts.

    The text that reaches the paragraphs has lost the indentation of the first
    line of each page (see TextExtractor). Where a rule needs it (the rule
    IndentedTailStartsParagraph), ParagraphMerger asks for the indentation of the
    line where the tail starts: the x of that line in points, against the x of the
    line below it, compared with the whole number that the book declares
    (GeometryDeclaration.first_line_indent_in_points).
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

    def __init__(
        self,
        page_geometries: PageGeometryRegistry,
        structural_info: StructuralInfoBase,
    ) -> None:
        self._page_geometries = page_geometries
        self._structural_info = structural_info

    @staticmethod
    def _left_x_pt(line: AlignedLine) -> float | None:
        """The x of the left end of the body text of a line: an initial or a
        raised mark does not start the text."""
        body_x = [span.x_pt for span in line.spans if span.role is SpanRole.BODY]
        return min(body_x) if body_x else None

    def declares_indent(self, page_number: int) -> bool:
        """Whether the geometry of the book declares, for the page, how far a
        first line sticks out to be indented."""
        return (
            self._structural_info.geometry_declaration(
                page_number
            ).first_line_indent_in_points
            > 0
        )

    def first_line_indentation(
        self, page_number: int, tail_text: str
    ) -> PageFirstLineIndentation:
        """The indentation of the line of the page where the tail starts, against
        the line below it: UNKNOWN when the geometry of the page was not read,
        when the book declares no indent, when no line of its top starts like the
        tail, or when that line or the one below it has no geometry."""
        aligned_page = self._page_geometries.get(page_number)
        minimum_indent = self._structural_info.geometry_declaration(
            page_number
        ).first_line_indent_in_points
        if aligned_page is None or minimum_indent == 0:
            return PageFirstLineIndentation.unknown()
        lines = [line for line in aligned_page.lines if line.text.strip()][
            : self.MAXIMUM_LINES_LOOKED_AT + 1
        ]
        wanted_letters = FontBlockFinder.letters_of(tail_text)[: self.LETTERS_TO_MATCH]
        if not wanted_letters:
            return PageFirstLineIndentation.unknown()
        for index, line in enumerate(lines[: self.MAXIMUM_LINES_LOOKED_AT]):
            line_letters = FontBlockFinder.letters_of(line.text)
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
            if self.NUMBERED_ITEM_START.match(second_line.text):
                return PageFirstLineIndentation.unknown()
            first_x_pt = self._left_x_pt(line)
            second_x_pt = self._left_x_pt(second_line)
            if first_x_pt is None or second_x_pt is None:
                return PageFirstLineIndentation.unknown()
            return PageFirstLineIndentation.of_lines(
                first_x_pt, second_x_pt, minimum_indent
            )
        return PageFirstLineIndentation.unknown()
