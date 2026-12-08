"""The indentation of the first printed line of a page, read in whitespaces of the
layout text (see PageTopLinesRegistry)."""

from pdf_to_markdown import (
    PageFirstLineIndentation,
    PageFirstLineIndentationKind,
    PageTopLinesRegistry,
)

FIRST_LINE_INDENT = PageFirstLineIndentationKind.FIRST_LINE_INDENT
NOT_INDENTED = PageFirstLineIndentationKind.NOT_INDENTED
UNKNOWN = PageFirstLineIndentationKind.UNKNOWN

PAGE_NUMBER = 2


def _registry(*page_lines):
    registry = PageTopLinesRegistry()
    registry.add(PAGE_NUMBER, "\n".join(page_lines))
    return registry


def _indentation(registry, tail_text):
    return registry.first_line_indentation(PAGE_NUMBER, tail_text)


class TestFirstLineIndentation:
    def test_a_first_line_indented_against_the_line_below_it(self):
        registry = _registry(
            "   You'll probably be surprised at how quickly your practice",
            "progresses when you do it every day.",
        )
        indentation = _indentation(registry, "You'll probably be surprised at how")
        assert indentation.kind is FIRST_LINE_INDENT
        assert indentation.first_line_spaces == 3
        assert indentation.second_line_spaces == 0

    def test_a_margin_start_is_not_indented(self):
        registry = _registry(
            "In Stages Nine and Ten, you fully unify the mind,",
            "and the practice goes on.",
        )
        assert _indentation(registry, "In Stages Nine and Ten").kind is NOT_INDENTED

    def test_a_block_indent_is_not_indented(self):
        registry = _registry(
            "      Mental pliancy, which is the defining characteristic",
            "      of the mind in Stage Eight.",
        )
        indentation = _indentation(registry, "Mental pliancy, which is")
        assert indentation.kind is NOT_INDENTED
        assert indentation.first_line_spaces == 6
        assert indentation.second_line_spaces == 6

    def test_a_hanging_indent_is_not_indented(self):
        registry = _registry(
            "(B) The only jhana factor present is equanimity",
            "                   (upekkha). Feelings of pleasure",
        )
        assert _indentation(registry, "(B) The only jhana").kind is NOT_INDENTED

    def test_one_more_space_is_not_enough(self):
        registry = _registry(" Next starts here,", "and goes on.")
        assert _indentation(registry, "Next starts here").kind is NOT_INDENTED

    def test_the_minimum_indent_is_two_whitespaces(self):
        registry = _registry("  Next starts here,", "and goes on.")
        assert _indentation(registry, "Next starts here").kind is FIRST_LINE_INDENT

    def test_a_running_header_above_the_tail_is_skipped(self):
        registry = _registry(
            "THE MIND ILLUMINATED",
            "",
            "   You'll probably be surprised at how quickly,",
            "it goes.",
        )
        assert _indentation(registry, "You'll probably be surprised").kind is (
            FIRST_LINE_INDENT
        )

    def test_the_lines_are_compared_as_letters(self):
        registry = _registry("   “You’ll” be -- surprised,", "it goes.")
        assert _indentation(registry, "You'll be surprised,").kind is FIRST_LINE_INDENT

    def test_a_first_line_without_a_line_below_it_is_unknown(self):
        registry = _registry("   You'll be surprised.")
        assert _indentation(registry, "You'll be surprised.") == (
            PageFirstLineIndentation.unknown()
        )

    def test_the_wrapped_line_of_an_endnote_above_a_numbered_item_is_unknown(self):
        registry = _registry(
            "   Deep jhanas, there is some degree of physical pleasure as well.",
            "30. Another note starts here.",
        )
        assert _indentation(registry, "Deep jhanas, there is some").kind is UNKNOWN

    def test_a_tail_that_is_not_on_the_page_is_unknown(self):
        registry = _registry("   Something else,", "entirely.")
        assert _indentation(registry, "You'll be surprised.").kind is UNKNOWN

    def test_a_page_that_was_not_kept_is_unknown(self):
        assert PageTopLinesRegistry().first_line_indentation(
            PAGE_NUMBER, "You'll be surprised."
        ).kind is (UNKNOWN)

    def test_a_tail_without_letters_is_unknown(self):
        registry = _registry("   -- ...", "5678")
        assert _indentation(registry, "-- ...").kind is UNKNOWN

    def test_a_tail_below_the_lines_looked_at_is_unknown(self):
        fillers = [f"filler line number {number} of the page" for number in range(20)]
        registry = _registry(*fillers, "   You'll be surprised,", "it goes.")
        assert _indentation(registry, "You'll be surprised,").kind is UNKNOWN
