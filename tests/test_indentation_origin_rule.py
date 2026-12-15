"""The rule IndentationIsCountedFromTheDeclaredOrigin: a page whose leftmost text
is not the margin has its indentation counted from the origin that the book
declares (see TypoRuleForGeometry)."""

import pytest

from pdf_to_markdown import (
    AlignedPage,
    ConverterError,
    GeometryBuilder,
    GeometryDeclaration,
    LineAligner,
    Span,
    TypoRuleForGeometry,
    TypoRuleRegister,
)
from pdf_to_markdown.typo_rules import IndentationIsCountedFromTheDeclaredOrigin

BODY_SIZE = 100
DECLARATION = GeometryDeclaration(
    indentation_origin_in_points=72, indentation_space_in_points=6
)


def _span(text, x_pt, baseline):
    return Span(text, x_pt, baseline, BODY_SIZE)


def _apply(page_text, spans, declaration=DECLARATION):
    geometry = GeometryBuilder(declaration).build(spans)
    aligned_page = LineAligner().align(page_text, geometry, 0)
    return IndentationIsCountedFromTheDeclaredOrigin().apply_to_page(
        page_text, aligned_page, declaration
    )


class TestPadding:
    def test_a_page_led_by_a_table_gets_the_spaces_of_the_distance_to_the_origin(self):
        # The table starts at 82.5, that is 10.5 points (2 spaces) from the origin
        spans = [_span("item", 89.3, 700), _span("TABLE", 82.5, 686)]
        assert _apply(" item\nTABLE", spans) == "   item\n  TABLE"

    def test_a_page_led_by_the_margin_is_left_as_it_is(self):
        spans = [_span("body", 72, 700), _span("item", 89.3, 686)]
        assert _apply("body\n   item", spans) == "body\n   item"

    def test_a_blank_line_stays_blank(self):
        spans = [_span("a", 82, 700), _span("b", 82, 672)]
        assert _apply("a\n\nb", spans) == "  a\n\n  b"

    def test_a_page_without_a_declared_origin_is_left_as_it_is(self):
        spans = [_span("item", 89.3, 700), _span("TABLE", 82.5, 686)]
        assert _apply(" item\nTABLE", spans, GeometryDeclaration()) == " item\nTABLE"


class TestDeclaration:
    def test_an_origin_declares_the_width_of_the_space(self):
        with pytest.raises(ConverterError):
            GeometryDeclaration(indentation_origin_in_points=72)

    def test_it_is_a_rule_for_geometry(self):
        rule = IndentationIsCountedFromTheDeclaredOrigin()
        assert isinstance(rule, TypoRuleForGeometry)
        assert rule.configurable


class TestEveryRuleForGeometry:
    def test_each_is_applied_with_the_page_and_the_declaration_of_the_page(self):
        for rule in TypoRuleRegister.default().geometry_rules():
            assert (
                rule.apply_to_page("text", AlignedPage(lines=()), GeometryDeclaration())
                == "text"
            ), rule.name
