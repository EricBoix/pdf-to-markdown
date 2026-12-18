"""The running header of a page is removed by the rule, from the pattern that the
book declares."""

import pytest

from pdf_to_markdown import ConverterError, StructuralInfoBase
from pdf_to_markdown.typo_rules import RunningHeaderIsRemovedByPattern

RULE = RunningHeaderIsRemovedByPattern()


class TestRule:
    def test_the_header_and_the_whitespace_after_it_are_removed(self):
        text = "12 | THE BOOK\n\n  The text of the page."
        assert RULE.remove(text, r"12 \| THE BOOK", 11) == "The text of the page."

    def test_a_header_is_looked_for_at_the_beginning_of_the_text_only(self):
        text = "x\nThe text of the page, with an x in it x."
        assert RULE.remove(text, "x", 3) == "The text of the page, with an x in it x."

    def test_an_empty_pattern_removes_nothing_but_the_leading_whitespace(self):
        assert RULE.remove("  \nText.", "", 3) == "Text."

    def test_a_header_that_is_not_found_stops_the_conversion_naming_the_page(self):
        with pytest.raises(ConverterError, match=r"page 12 \(index 11\)"):
            RULE.remove("Another header\nText.", r"12 \| THE BOOK", 11)

    def test_the_pattern_is_a_regular_expression(self):
        text = "Header   |  7\nText."
        assert RULE.remove(text, r"Header\s*\|\s*7", 6) == "Text."


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1


class TestStructuralInformation:
    def test_a_page_has_no_header_by_default(self):
        assert _Declaring().get_page_header(None) == ""


class TestHeaderOf:
    def test_the_header_that_remove_takes_from_the_page(self):
        assert RULE.header_of("12 | THE BOOK\n\nText.", r"12 \| THE BOOK") == (
            "12 | THE BOOK"
        )

    def test_a_page_without_the_header_has_none(self):
        assert RULE.header_of("Text.", r"12 \| THE BOOK") == ""
