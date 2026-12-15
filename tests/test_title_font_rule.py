"""A line that ends a page, set in a font of the titles, is the title of a level: the
pattern of the titles of a book, which needs blank lines after the title, does not
see it."""

from pdf_to_markdown import (
    FontBlockMarker,
    GeometryBuilder,
    GeometryDeclaration,
    Span,
    StructuralInfoBase,
    TitlePlaceholder,
)
from pdf_to_markdown.typo_rules import TitleEndingAPageIsSetInATitleFont

from .fixtures.fixture_geometry import geometry_registry_of

TITLE_FONT = "MinionPro-It"
BODY_FONT = "MinionPro-Regular"
RULE_NAME = "TitleEndingAPageIsSetInATitleFont"


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({RULE_NAME})
    geometry = GeometryDeclaration(
        styles={GeometryDeclaration.TITLE: frozenset({(TITLE_FONT, 166)})}
    )


class _DeclaringNoFont(_Declaring):
    geometry = GeometryDeclaration()


def _marker(structural_info_class, last_fragment_font=TITLE_FONT, last_size=166):
    structural_info = structural_info_class()
    page_geometries = geometry_registry_of(
        {
            5: [
                ("/AAAAAB+" + BODY_FONT, "Running text.", 144),
                (
                    "/AAAAAC+" + last_fragment_font,
                    "A Long Title of a Section",
                    last_size,
                ),
            ]
        },
        structural_info.geometry,
    )
    return FontBlockMarker(structural_info, page_geometries)


PAGE_TEXT = "Running text.\n\n   A Long Title of a Section"
MARKED_PAGE_TEXT = "Running text.\n\n<<title:A Long Title of a Section>>"


class TestRule:
    rule = TitleEndingAPageIsSetInATitleFont()
    declaration = _Declaring.geometry

    def _span(self, font_name, size_in_tenths):
        (span,) = (
            GeometryBuilder(self.declaration)
            .build([Span("A Title", 56, 700, size_in_tenths, font_name)])
            .spans
        )
        return span

    def test_a_font_and_a_size_of_the_titles(self):
        assert self.rule.is_set_in_a_title_font(self._span(TITLE_FONT, 166))

    def test_the_subset_prefix_of_the_font_does_not_count(self):
        assert self.rule.is_set_in_a_title_font(
            self._span("/AAAAAC+" + TITLE_FONT, 166)
        )

    def test_the_same_font_at_another_size_is_no_title(self):
        assert not self.rule.is_set_in_a_title_font(self._span(TITLE_FONT, 108))

    def test_another_font_at_the_size_of_the_titles_is_no_title(self):
        assert not self.rule.is_set_in_a_title_font(self._span(BODY_FONT, 166))

    def test_the_title_is_replaced_by_its_placeholder(self):
        placeholder = self.rule.placeholder_for("   A Title  ")
        assert placeholder == "<<title:A Title>>"
        assert TitlePlaceholder.PATTERN.fullmatch(placeholder)


class TestMarker:
    def test_the_last_line_set_in_a_title_font_becomes_a_placeholder(self):
        assert _marker(_Declaring).mark(PAGE_TEXT, 5) == MARKED_PAGE_TEXT

    def test_a_last_line_in_the_font_of_the_titles_at_another_size_is_left(self):
        assert _marker(_Declaring, last_size=108).mark(PAGE_TEXT, 5) == PAGE_TEXT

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

    def test_a_page_without_geometry_is_left(self):
        assert _marker(_Declaring).mark(PAGE_TEXT, 6) == PAGE_TEXT

    def test_a_rule_that_holds_without_font_is_reported(self, caplog):
        caplog.set_level("WARNING", logger="pdf_to_markdown")
        _marker(_DeclaringNoFont)
        assert "declares no title style" in caplog.text


class TestMarkingTheEndingTitleAlone:
    """The title that ends a page is marked before the text is split into the levels
    that a title names (see LevelBreaker): only the title is marked then, the
    captions and the boxes are left to the splitter of paragraphs."""

    def test_the_last_line_set_in_a_title_font_becomes_a_placeholder(self):
        assert _marker(_Declaring).mark_ending_title(PAGE_TEXT, 5) == MARKED_PAGE_TEXT

    def test_marking_twice_changes_nothing_more(self):
        marker = _marker(_Declaring)
        once = marker.mark_ending_title(PAGE_TEXT, 5)
        assert marker.mark_ending_title(once, 5) == once
        assert marker.mark(once, 5) == once

    def test_a_last_line_in_another_font_is_left(self):
        marker = _marker(_Declaring, last_fragment_font="CronosPro-LtIt")
        assert marker.mark_ending_title(PAGE_TEXT, 5) == PAGE_TEXT

    def test_nothing_is_marked_when_the_rule_does_not_hold(self):
        class _Silent(_Declaring):
            valid_rules = frozenset()

        assert _marker(_Silent).mark_ending_title(PAGE_TEXT, 5) == PAGE_TEXT
