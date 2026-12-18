"""The rule ReadingOrderIsLineOrder inside a page: the lines of the text go down
the page, as the geometry of the page tells (see its trap)."""

from pdf_to_markdown import (
    AlignedLine,
    AlignedPage,
    GeometryLine,
    Span,
    StructuralInfoBase,
    TextExtractor,
)
from pdf_to_markdown.typo_rules import ReadingOrderIsLineOrder

BODY_SIZE = 100
TOLERANCE = 3


def _line(line_index, *baselines):
    """A line of the text whose geometry lines stand at the given baselines."""
    return AlignedLine(
        line_index,
        f"line {line_index}",
        tuple(
            GeometryLine(
                baseline, (Span(f"line {line_index}", 56, baseline, BODY_SIZE),)
            )
            for baseline in baselines
        ),
    )


def _violations(*lines, tolerance=TOLERANCE):
    return ReadingOrderIsLineOrder().order_violations_of_page(
        4, AlignedPage(lines=tuple(lines)), tolerance
    )


class TestLinesGoingDownThePage:
    def test_lines_in_the_order_of_the_page_are_fine(self):
        assert _violations(_line(0, 700), _line(1, 686), _line(2, 672)) == []

    def test_a_line_that_stands_above_the_one_before_it_is_reported(self):
        violations = _violations(_line(0, 686), _line(1, 700))
        assert len(violations) == 1
        assert "page 5" in violations[0]
        assert "line 2" in violations[0] and "line 1" in violations[0]

    def test_the_declared_tolerance_is_allowed(self):
        assert _violations(_line(0, 700), _line(1, 703)) == []
        assert len(_violations(_line(0, 700), _line(1, 704))) == 1

    def test_a_line_cut_into_geometry_lines_spans_from_its_highest_to_its_lowest(
        self,
    ):
        assert _violations(_line(0, 700, 690), _line(1, 686)) == []
        assert len(_violations(_line(0, 700, 690), _line(1, 695))) == 1

    def test_lines_without_geometry_are_left_aside(self):
        assert (
            _violations(_line(0, 700), AlignedLine(1, "no geometry"), _line(2, 686))
            == []
        )

    def test_the_empty_lines_do_not_count(self):
        assert _violations(_line(0, 700), AlignedLine(1, ""), _line(2, 686)) == []


class _Holding(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({"ReadingOrderIsLineOrder"})


class TestTheExtractorChecksTheOrder:
    def test_a_document_holding_the_rule_gives_it_to_the_extractor(self):
        extractor = TextExtractor(reader=None, structural_info=_Holding())
        assert extractor._reading_order_rule is not None

    def test_a_document_that_does_not_hold_it_does_not(self):
        class _NotHolding(_Holding):
            valid_rules = frozenset()

        extractor = TextExtractor(reader=None, structural_info=_NotHolding())
        assert extractor._reading_order_rule is None
