"""A line that ends a page, set in a font of the headings, is a heading: the pattern
of the headings of a book, which needs blank lines after the title, does not see it."""

from pdf_to_markdown import (
    FontBlockMarker,
    HeadingPlaceholder,
    PageFontRegistry,
    StructuralInfoBase,
)
from pdf_to_markdown.Part import PartKind
from pdf_to_markdown.Splitter import ParagraphAndBlockquoteSplitter
from pdf_to_markdown.typo_rules import HeadingEndingAPageIsSetInAHeadingFont

HEADING_FONT = "MinionPro-It"
BODY_FONT = "MinionPro-Regular"
RULE_NAME = "HeadingEndingAPageIsSetInAHeadingFont"


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({RULE_NAME})
    heading_fonts = frozenset({(HEADING_FONT, 23)})


class _DeclaringNoFont(_Declaring):
    heading_fonts = frozenset()


def _marker(structural_info_class, last_fragment_font=HEADING_FONT, last_size=23):
    page_fonts = PageFontRegistry()
    page_fonts.add(
        5,
        [
            ("/AAAAAB+" + BODY_FONT, "Running text."),
            ("/AAAAAC+" + last_fragment_font, "A Long Title of a Section"),
        ],
        [20, last_size],
    )
    return FontBlockMarker(structural_info_class(), page_fonts)


PAGE_TEXT = "Running text.\n\n   A Long Title of a Section"


class TestRule:
    rule = HeadingEndingAPageIsSetInAHeadingFont(frozenset({(HEADING_FONT, 23)}))

    def test_a_font_and_a_size_of_the_headings(self):
        assert self.rule.is_set_in_a_heading_font(HEADING_FONT, 23.0)

    def test_the_same_font_at_another_size_is_no_heading(self):
        assert not self.rule.is_set_in_a_heading_font(HEADING_FONT, 15)

    def test_the_heading_is_replaced_by_its_placeholder(self):
        placeholder = self.rule.placeholder_for("   A Title  ")
        assert placeholder == "<<heading:A Title>>"
        assert HeadingPlaceholder.PATTERN.fullmatch(placeholder)


class TestMarker:
    def test_the_last_line_set_in_a_heading_font_becomes_a_placeholder(self):
        assert _marker(_Declaring).mark(PAGE_TEXT, 5) == (
            "Running text.\n\n<<heading:A Long Title of a Section>>"
        )

    def test_a_last_line_in_the_font_of_the_headings_at_another_size_is_left(self):
        assert _marker(_Declaring, last_size=15).mark(PAGE_TEXT, 5) == PAGE_TEXT

    def test_a_last_line_in_another_font_is_left(self):
        assert _marker(_Declaring, last_fragment_font="CronosPro-LtIt").mark(
            PAGE_TEXT, 5
        ) == (PAGE_TEXT)

    def test_a_piece_of_the_page_that_does_not_end_it_is_left(self):
        text = "Running text.\n\n   Another line"
        assert _marker(_Declaring).mark(text, 5) == text

    def test_nothing_is_marked_when_the_rule_does_not_hold(self):
        class _Silent(_Declaring):
            valid_rules = frozenset()

        assert _marker(_Silent).mark(PAGE_TEXT, 5) == PAGE_TEXT

    def test_a_rule_that_holds_without_font_is_reported(self, caplog):
        caplog.set_level("WARNING", logger="pdf_to_markdown")
        _marker(_DeclaringNoFont)
        assert "declares no heading font" in caplog.text


class TestSplitter:
    def test_the_placeholder_is_a_heading_part_between_the_paragraphs(self):
        splitter = ParagraphAndBlockquoteSplitter(r"\n\n", r"^$(?!)")
        parts = splitter.split(
            "First paragraph.\n\n" + HeadingPlaceholder.make("A Title")
        )
        assert [(part.kind, part.text) for part in parts] == [
            (PartKind.PARAGRAPH, "First paragraph."),
            (PartKind.HEADING, "A Title"),
        ]
