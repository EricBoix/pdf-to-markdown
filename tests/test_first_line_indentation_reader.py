"""The indentation of the first printed line of a page, read in points from the
geometry of the page (see FirstLineIndentationReader). The lines of the tests
stand for the indentation by leading spaces, see fixture_geometry."""

from pdf_to_markdown import (
    FirstLineIndentationReader,
    GeometryDeclaration,
    PageFirstLineIndentation,
    PageFirstLineIndentationKind,
    PageGeometryRegistry,
    StructuralInfoBase,
)

from .fixtures.fixture_geometry import (
    POINTS_PER_SPACE,
    registry_of_indented_lines,
)

FIRST_LINE_INDENT = PageFirstLineIndentationKind.FIRST_LINE_INDENT
NOT_INDENTED = PageFirstLineIndentationKind.NOT_INDENTED
UNKNOWN = PageFirstLineIndentationKind.UNKNOWN

PAGE_NUMBER = 2
# Two spaces are 8 points: more than 5, while one space (4) is less
MINIMUM_INDENT_IN_POINTS = 5


class _StructuralInfo(StructuralInfoBase):
    pages_info = {}
    total_page_number = 3
    geometry = GeometryDeclaration(first_line_indent_in_points=MINIMUM_INDENT_IN_POINTS)


class _StructuralInfoDeclaringNoIndent(StructuralInfoBase):
    pages_info = {}
    total_page_number = 3


def _reader(*page_lines, structural_info_class=_StructuralInfo):
    return FirstLineIndentationReader(
        registry_of_indented_lines(PAGE_NUMBER, page_lines),
        structural_info_class(),
    )


def _indentation(reader, tail_text):
    return reader.first_line_indentation(PAGE_NUMBER, tail_text)


class TestFirstLineIndentation:
    def test_a_first_line_indented_against_the_line_below_it(self):
        reader = _reader(
            "   You'll probably be surprised at how quickly your practice",
            "progresses when you do it every day.",
        )
        indentation = _indentation(reader, "You'll probably be surprised at how")
        assert indentation.kind is FIRST_LINE_INDENT
        assert indentation.first_line_x_pt - indentation.second_line_x_pt == (
            3 * POINTS_PER_SPACE
        )

    def test_a_margin_start_is_not_indented(self):
        reader = _reader(
            "In Stages Nine and Ten, you fully unify the mind,",
            "and the practice goes on.",
        )
        assert _indentation(reader, "In Stages Nine and Ten").kind is NOT_INDENTED

    def test_a_block_indent_is_not_indented(self):
        reader = _reader(
            "      Mental pliancy, which is the defining characteristic",
            "      of the mind in Stage Eight.",
        )
        indentation = _indentation(reader, "Mental pliancy, which is")
        assert indentation.kind is NOT_INDENTED
        assert indentation.first_line_x_pt == indentation.second_line_x_pt

    def test_a_hanging_indent_is_not_indented(self):
        reader = _reader(
            "(B) The only jhana factor present is equanimity",
            "                   (upekkha). Feelings of pleasure",
        )
        assert _indentation(reader, "(B) The only jhana").kind is NOT_INDENTED

    def test_a_smaller_indent_than_the_declared_one_is_not_enough(self):
        reader = _reader(" Next starts here,", "and goes on.")
        assert _indentation(reader, "Next starts here").kind is NOT_INDENTED

    def test_the_minimum_indent_is_the_declared_number_of_points(self):
        reader = _reader("  Next starts here,", "and goes on.")
        assert _indentation(reader, "Next starts here").kind is FIRST_LINE_INDENT

    def test_a_running_header_above_the_tail_is_skipped(self):
        reader = _reader(
            "THE MIND ILLUMINATED",
            "",
            "   You'll probably be surprised at how quickly,",
            "it goes.",
        )
        assert _indentation(reader, "You'll probably be surprised").kind is (
            FIRST_LINE_INDENT
        )

    def test_the_lines_are_compared_as_letters(self):
        reader = _reader("   “You’ll” be -- surprised,", "it goes.")
        assert _indentation(reader, "You'll be surprised,").kind is FIRST_LINE_INDENT

    def test_a_first_line_without_a_line_below_it_is_unknown(self):
        reader = _reader("   You'll be surprised.")
        assert _indentation(reader, "You'll be surprised.") == (
            PageFirstLineIndentation.unknown()
        )

    def test_the_wrapped_line_of_an_endnote_above_a_numbered_item_is_unknown(self):
        reader = _reader(
            "   Deep jhanas, there is some degree of physical pleasure as well.",
            "30. Another note starts here.",
        )
        assert _indentation(reader, "Deep jhanas, there is some").kind is UNKNOWN

    def test_a_tail_that_is_not_on_the_page_is_unknown(self):
        reader = _reader("   Something else,", "entirely.")
        assert _indentation(reader, "You'll be surprised.").kind is UNKNOWN

    def test_a_page_whose_geometry_was_not_read_is_unknown(self):
        reader = FirstLineIndentationReader(PageGeometryRegistry(), _StructuralInfo())
        assert _indentation(reader, "You'll be surprised.").kind is UNKNOWN

    def test_a_book_that_declares_no_indent_knows_nothing_of_it(self):
        reader = _reader(
            "   Next starts here,",
            "and goes on.",
            structural_info_class=_StructuralInfoDeclaringNoIndent,
        )
        assert _indentation(reader, "Next starts here").kind is UNKNOWN

    def test_a_tail_without_letters_is_unknown(self):
        reader = _reader("   -- ...", "5678")
        assert _indentation(reader, "-- ...").kind is UNKNOWN

    def test_a_tail_below_the_lines_looked_at_is_unknown(self):
        fillers = [f"filler line number {number} of the page" for number in range(20)]
        reader = _reader(*fillers, "   You'll be surprised,", "it goes.")
        assert _indentation(reader, "You'll be surprised,").kind is UNKNOWN
