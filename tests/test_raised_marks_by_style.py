"""A book whose references are set in a size that other text shares (The Mind
Illuminated: 10.8 points, the size of its sidebars) declares its raised marks by
style, with a minimum offset (see GeometryDeclaration.raised_mark_minimum_offset)."""

import pytest

from pdf_to_markdown import (
    ConverterError,
    GeometryBuilder,
    GeometryDeclaration,
    LineAligner,
    Span,
    SpanRole,
)
from pdf_to_markdown.typo_rules import (
    FootnoteMarkIsDropped,
    FootnoteReferenceIsSetInASmallerSize,
    FragmentSpaceIsKept,
)

BODY_SIZE = 144
SHARED_SIZE = 108

BY_STYLE = GeometryDeclaration(
    baseline_tolerance=3,
    raised_mark_minimum_offset=1,
    raised_mark_maximum_offset=3,
    styles={GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, SHARED_SIZE)})},
)


def _span(text, x_pt, baseline, size=BODY_SIZE):
    return Span(text, x_pt, baseline, size)


def _roles(geometry):
    return {span.text: span.role for line in geometry.lines for span in line.spans}


class TestTheDeclaration:
    def test_a_book_declares_its_marks_by_size_or_by_style_not_both(self):
        with pytest.raises(ConverterError, match="by one only"):
            GeometryDeclaration(
                raised_mark_sizes_in_tenths=frozenset({58}),
                raised_mark_minimum_offset=1,
                raised_mark_maximum_offset=3,
                styles={
                    GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, 108)})
                },
            )

    def test_the_marks_by_style_need_the_style(self):
        with pytest.raises(ConverterError, match="footnote_reference"):
            GeometryDeclaration(
                raised_mark_minimum_offset=1, raised_mark_maximum_offset=3
            )

    def test_the_maximum_offset_is_not_below_the_minimum(self):
        with pytest.raises(ConverterError, match="not below"):
            GeometryDeclaration(
                raised_mark_minimum_offset=3,
                raised_mark_maximum_offset=2,
                styles={
                    GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, 108)})
                },
            )

    def test_the_minimum_offset_is_a_whole_number(self):
        with pytest.raises(ConverterError):
            GeometryDeclaration(raised_mark_minimum_offset=1.5)

    def test_by_default_the_marks_are_those_of_a_size(self):
        assert not GeometryDeclaration().raised_marks_are_of_a_style
        assert BY_STYLE.raised_marks_are_of_a_style


class TestTheBuilder:
    def test_digits_of_the_style_that_sit_raised_are_marks(self):
        geometry = GeometryBuilder(BY_STYLE).build(
            [
                _span("mindfulness.", 56, 355),
                _span("3", 114, 358, SHARED_SIZE),
                _span("This is", 130, 355),
            ]
        )
        assert len(geometry.lines) == 1
        assert _roles(geometry)["3"] is SpanRole.RAISED_MARK

    def test_text_of_the_shared_size_builds_lines_and_is_no_mark(self):
        geometry = GeometryBuilder(BY_STYLE).build(
            [
                _span("A sidebar line", 56, 300, SHARED_SIZE),
                _span("and its end", 200, 300, SHARED_SIZE),
            ]
        )
        assert [line.key for line in geometry.lines] == ["Asidebarlineanditsend"]
        assert set(_roles(geometry).values()) == {SpanRole.BODY}

    def test_digits_at_the_level_of_the_line_are_no_mark(self):
        geometry = GeometryBuilder(BY_STYLE).build(
            [_span("Stage", 56, 300), _span("12", 120, 300, SHARED_SIZE)]
        )
        assert [line.key for line in geometry.lines] == ["Stage12"]
        assert _roles(geometry)["12"] is SpanRole.BODY

    def test_digits_raised_beyond_the_maximum_offset_are_no_mark(self):
        geometry = GeometryBuilder(BY_STYLE).build(
            [_span("word", 56, 300), _span("7", 120, 304, SHARED_SIZE)]
        )
        assert _roles(geometry)["7"] is SpanRole.BODY

    def test_a_line_of_digits_alone_still_has_its_line(self):
        geometry = GeometryBuilder(BY_STYLE).build(
            [_span("12", 56, 300, SHARED_SIZE), _span("13", 90, 300, SHARED_SIZE)]
        )
        assert [line.key for line in geometry.lines] == ["1213"]

    def test_a_mark_that_is_no_digits_is_no_mark(self):
        geometry = GeometryBuilder(BY_STYLE).build(
            [_span("word", 56, 300), _span("*", 120, 302, SHARED_SIZE)]
        )
        assert _roles(geometry)["*"] is SpanRole.BODY


class TestTheRules:
    PAGE_TEXT = "   The fire burns in the same system.11"
    SPANS = [
        _span("The fire burns in the same system.", 56, 355),
        _span("11", 300, 358, SHARED_SIZE),
    ]

    def _aligned(self):
        geometry = GeometryBuilder(BY_STYLE).build(self.SPANS)
        return LineAligner().align(self.PAGE_TEXT, geometry, 0), geometry

    def test_the_rule_drops_the_marks_of_the_style(self):
        aligned_page, _ = self._aligned()
        assert (
            FootnoteMarkIsDropped().apply_to_page(
                self.PAGE_TEXT, aligned_page, BY_STYLE
            )
            == "   The fire burns in the same system."
        )

    def test_the_rule_of_the_page_end_references_finds_nothing_left_to_remove(self):
        # Both rules read the style: once the mark is dropped, the sentence no
        # longer ends with digits and the page-end rule leaves it as it is
        _, geometry = self._aligned()
        sentence = "The fire burns in the same system."
        assert (
            FootnoteReferenceIsSetInASmallerSize().without_the_reference(
                sentence, geometry.spans
            )
            == sentence
        )

    def test_the_page_end_rule_still_finds_the_reference_when_the_marks_stay(self):
        _, geometry = self._aligned()
        assert (
            FootnoteReferenceIsSetInASmallerSize().without_the_reference(
                "The fire burns in the same system.11", geometry.spans
            )
            == "The fire burns in the same system."
        )

    def test_the_space_rule_runs_first_and_is_not_disturbed_by_the_marks(self):
        page_text = "   fire burns.11 Next"
        spans = [
            _span("fire burns.", 56, 355),
            _span("11", 120, 358, SHARED_SIZE),
            _span(" ", 140, 355),
            _span("Next", 150, 355),
        ]
        geometry = GeometryBuilder(BY_STYLE).build(spans)
        aligned_page = LineAligner().align(page_text, geometry, 0)
        with_spaces = FragmentSpaceIsKept().apply_to_page(
            page_text, aligned_page, BY_STYLE
        )
        assert (
            FootnoteMarkIsDropped().apply_to_page(with_spaces, aligned_page, BY_STYLE)
            == "   fire burns. Next"
        )
