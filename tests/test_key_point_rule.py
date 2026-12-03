"""A key point box is written as a pull quote, from the pattern the book declares."""

from pdf_to_markdown import StructuralInfoBase
from pdf_to_markdown.typo_rules import KeyPointIsAPullQuote

RULE = KeyPointIsAPullQuote()
KEY_POINT_PATTERN = (
    r"^ *(KEY POINT [^\n]*)\n(?: {4,}([A-Z,:\- ]+)\n)?\n"
    r"((?: {3}\S[^\n]*(?:\n|\Z))+)"
)
KEY_POINT_TITLE_PATTERN = r"^ *KEY POINT [^\n]*"

BOX = (
    "Some text.\n"
    "          KEY POINT ONE: THE CONSCIOUS MIND AND THE MIND-\n"
    "                                SYSTEM\n"
    "\n"
    "   The conscious mind doesn't actually do anything.\n"
    "   It is a screen.\n"
    "\n"
    "   Next paragraph."
)


class TestRewrite:
    def test_the_box_is_written_as_a_pull_quote_with_its_title_glued_back(self):
        assert RULE.rewrite(BOX, KEY_POINT_PATTERN) == (
            "Some text.\n"
            "    **KEY POINT ONE: THE CONSCIOUS MIND AND THE MIND-SYSTEM**\n"
            "    The conscious mind doesn't actually do anything.\n"
            "    It is a screen.\n"
            "\n"
            "   Next paragraph."
        )

    def test_a_title_on_one_line_keeps_it(self):
        text = "   KEY POINT TWO: A MIND\n\n   One line.\n"
        assert RULE.rewrite(text, KEY_POINT_PATTERN) == (
            "    **KEY POINT TWO: A MIND**\n    One line.\n"
        )

    def test_a_text_without_box_is_left_as_it_is(self):
        text = "   Running text, no box."
        assert RULE.rewrite(text, KEY_POINT_PATTERN) == text


class TestTrap:
    def test_a_title_without_its_body_is_reported(self):
        text = "   KEY POINT THREE: LONELY TITLE\nNo blank line, no body."
        assert RULE.titles_without_a_box(
            text, KEY_POINT_PATTERN, KEY_POINT_TITLE_PATTERN
        ) == ["KEY POINT THREE: LONELY TITLE"]

    def test_a_title_in_a_box_is_not_reported(self):
        assert (
            RULE.titles_without_a_box(BOX, KEY_POINT_PATTERN, KEY_POINT_TITLE_PATTERN)
            == []
        )


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1


class TestDeclaration:
    def test_a_document_has_no_key_point_box_by_default(self):
        assert _Declaring.key_point_pattern is None
        assert _Declaring.key_point_title_pattern is None
