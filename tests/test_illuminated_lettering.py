"""The rule IlluminatedLettering puts the illuminated initial of a page back, found
by the delimiter that the page declares or by the pattern of its text (see
docs/rules_configurable.md)."""

import logging

import pytest

from pdf_to_markdown import ConverterError, StructuralInfoBase
from pdf_to_markdown.DiagnosticsReporter import DiagnosticsReporter
from pdf_to_markdown.DocumentBreaker import DocumentBreaker
from pdf_to_markdown.PageInfo import PageInfo
from pdf_to_markdown.typo_rules import IlluminatedLettering

RULE = IlluminatedLettering()
# The pattern that separates the first lines of a chapter in the text of its page
SEPARATOR_REGEX = r"\n\n"
# The text that pypdf extracts from a chapter starting with the initial "W" then
# "words": the initial ends alone on a line, within the first sentence
DELIMITED_PAGE_TEXT = (
    "   hen I began to meditate,\nWwords came to me slowly. And the text goes on."
)


class TestRepairByDelimiter:
    def test_the_initial_is_put_back_before_the_first_word(self):
        repaired = RULE.repair("   When I began\nWwords", "Wwords", SEPARATOR_REGEX, 20)
        assert "Wwords" not in repaired
        assert repaired.startswith("W")

    def test_the_text_after_the_delimiter_is_left_as_it_is(self):
        repaired = RULE.repair(DELIMITED_PAGE_TEXT, "Wwords", SEPARATOR_REGEX, 20)
        assert repaired.endswith(" came to me slowly. And the text goes on.")

    def test_a_page_that_opens_no_chapter_keeps_the_spacing_of_its_first_lines(self):
        text = "\n\n  hen I began\nWwords came."
        repaired = RULE.repair(text, "Wwords", None, 20)
        assert repaired.startswith("\n\n")

    def test_a_delimiter_that_is_not_found_stops_the_conversion_naming_the_page(self):
        with pytest.raises(ConverterError, match=r"page 21 \(index 20\)"):
            RULE.repair(DELIMITED_PAGE_TEXT, "Zzzz", SEPARATOR_REGEX, 20)

    def test_a_delimiter_found_more_than_once_stops_the_conversion(self):
        twice = "   hen I began\nWwords came,\nWwords again."
        with pytest.raises(ConverterError, match="more than once"):
            RULE.repair(twice, "Wwords", SEPARATOR_REGEX, 20)


class TestRepairByPattern:
    def test_an_initial_that_is_a_letter_goes_back_to_the_first_word(self):
        text = (
            "5. THE THREE CHARACTERISTICS\n\n\n\n"
            "     he three characteristics of impermanence are so central to\n"
            "Tthe Buddha's teachings that it is almost inconceivable how\n"
            "little attention\n"
        )
        repaired = RULE.repair(text, None, None, 44)
        assert "     The three characteristics of impermanence" in repaired
        assert "\nthe Buddha's teachings" in repaired

    def test_an_initial_that_is_a_word_goes_back_to_the_first_word(self):
        text = (
            "1. INTRODUCTION\n\n\n\n"
            "   f you have not yet read the Foreword and Warning, please\n"
            "I often been called a path\n"
        )
        repaired = RULE.repair(text, None, None, 26)
        assert "   If you have not yet read" in repaired
        assert "\noften been called a path" in repaired

    def test_the_text_that_follows_the_two_lines_is_left_as_it_is(self):
        text = "TITLE\n\n\n\n  he text\nTthat goes\nand the rest.\n"
        assert RULE.repair(text, None, None, 3).endswith("\nand the rest.\n")


class TestTrap:
    def test_a_page_whose_first_line_is_not_missing_its_letter_is_refused(self):
        text = (
            "PREFACE TO THE SECOND EDITION\n\n\n\n"
            "I started writing the small pamphlets and\n"
            "locally printed books\n"
        )
        with pytest.raises(ConverterError, match=r"page 13 \(index 12\)"):
            RULE.repair(text, None, None, 12)

    def test_a_page_that_is_no_title_followed_by_blank_lines_is_refused(self):
        with pytest.raises(ConverterError, match=r"page 5 \(index 4\)"):
            RULE.repair("Just a line\nand another\n", None, None, 4)

    def test_a_page_whose_first_two_lines_are_not_filled_is_refused(self):
        with pytest.raises(ConverterError, match="not both filled"):
            RULE.repair("TITLE\n\n\n\n  he text\n\nrest\n", None, None, 4)


class TestDeclaration:
    def test_a_page_declares_an_illumination_with_its_delimiter(self):
        page_info = PageInfo.from_declaration(
            3, {"illumination": True, "illumination_delimiter": "Wwords"}
        )
        assert page_info.illumination
        assert page_info.illumination_delimiter == "Wwords"

    def test_a_page_declares_an_illumination_without_delimiter(self):
        page_info = PageInfo.from_declaration(3, {"illumination": True})
        assert page_info.illumination
        assert page_info.illumination_delimiter is None

    def test_a_page_has_no_illumination_by_default(self):
        page_info = PageInfo.from_declaration(3, {})
        assert not page_info.illumination
        assert page_info.illumination_delimiter is None

    def test_a_delimiter_without_the_illumination_flag_is_refused(self):
        with pytest.raises(ConverterError, match="Page 3 declares an illumination"):
            PageInfo.from_declaration(3, {"illumination_delimiter": "Wwords"})

    def test_a_delimiter_that_is_empty_is_refused(self):
        with pytest.raises(ConverterError, match="non empty string"):
            PageInfo.from_declaration(
                3, {"illumination": True, "illumination_delimiter": ""}
            )


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({"IlluminatedLettering"})


class TestStructuralInformation:
    def test_the_rule_is_one_of_the_package_and_a_book_can_declare_it(self):
        assert _Declaring().rule_if_holds("IlluminatedLettering") is not None

    def test_the_rule_is_unknown_to_a_document_that_declares_nothing(self):
        class Silent(_Declaring):
            valid_rules = frozenset()

        assert Silent().rule_if_holds("IlluminatedLettering") is None


class TestPageThatDeclaresAnIlluminationWithoutTheRule:
    """The document does not hold the rule: the page is left as it is, and reported
    by the diagnostics channel."""

    def test_the_page_is_left_as_it_is_and_reported(self, caplog):
        class Page:
            page_number = 25
            text = "TITLE\n\n\n\n  he text\nTthat goes\n"

        class Declaring(_Declaring):
            valid_rules = frozenset()
            pages_info = {25: {"illumination": True}}
            total_page_number = 26

        breaker = DocumentBreaker.__new__(DocumentBreaker)
        breaker.structural_info = Declaring()
        breaker._illumination_rule = None
        breaker._diagnostics = DiagnosticsReporter()
        page = Page()
        with caplog.at_level(logging.WARNING, logger="pdf_to_markdown"):
            breaker._repair_illumination(page, True)
        assert page.text == "TITLE\n\n\n\n  he text\nTthat goes\n"
        assert [record.getMessage() for record in caplog.records] == [
            "IlluminatedLettering: the page 26 (index 25) declares an illumination "
            "but the document does not hold the rule: the page is left as it is."
        ]
