"""The rule FootnoteMarkIsDropped: the raised marks that the geometry layer finds
are dropped from the text of the page (see TypoRuleForGeometry)."""

from unittest.mock import MagicMock

from pdf_to_markdown import (
    GeometryBuilder,
    GeometryDeclaration,
    LineAligner,
    PageGeometryRegistry,
    RuleListing,
    Span,
    StructuralInfoBase,
    TextExtractor,
    TypoRuleForGeometry,
)
from pdf_to_markdown.typo_rules import FootnoteMarkIsDropped

BODY_SIZE = 100
MARK_SIZE = 58
RULE_NAME = "FootnoteMarkIsDropped"

DECLARATION = GeometryDeclaration(
    baseline_tolerance=3,
    raised_mark_sizes_in_tenths=frozenset({MARK_SIZE}),
    raised_mark_maximum_offset=4,
)


def _span(text, x_pt, baseline, size=BODY_SIZE):
    return Span(text, x_pt, baseline, size)


def _apply(page_text, spans, declaration=DECLARATION):
    geometry = GeometryBuilder(declaration).build(spans)
    aligned_page = LineAligner().align(page_text, geometry, 0)
    return FootnoteMarkIsDropped().apply_to_page(page_text, aligned_page, declaration)


class TestDroppingTheMarks:
    def test_a_mark_glued_to_a_word_is_dropped(self):
        spans = [
            _span("mindfulness.", 56, 355),
            _span("3", 114, 358, MARK_SIZE),
            _span("This is the next sentence.", 130, 355),
        ]
        assert (
            _apply("   mindfulness.3 This is the next sentence.", spans)
            == "   mindfulness. This is the next sentence."
        )

    def test_a_mark_in_the_middle_of_a_line_is_dropped(self):
        spans = [
            _span("the Abhidhamma", 56, 355),
            _span("1", 140, 358, MARK_SIZE),
            _span("section of the Pali", 146, 355),
        ]
        assert (
            _apply("the Abhidhamma1 section of the Pali", spans)
            == "the Abhidhamma section of the Pali"
        )

    def test_the_marks_of_several_lines_are_dropped_and_the_others_kept(self):
        spans = [
            _span("first line", 56, 700),
            _span("2", 120, 703, MARK_SIZE),
            _span("second line", 56, 686),
            _span("third line", 56, 672),
            _span("12", 120, 675, MARK_SIZE),
        ]
        assert (
            _apply("first line2\nsecond line\nthird line12", spans)
            == "first line\nsecond line\nthird line"
        )

    def test_a_mark_of_several_characters_is_dropped_whole(self):
        spans = [_span("word", 56, 355), _span("12", 100, 358, MARK_SIZE)]
        assert _apply("word12", spans) == "word"

    def test_the_spacing_of_the_text_is_left_as_it_is(self):
        spans = [_span("word", 56, 355), _span("3", 100, 358, MARK_SIZE)]
        assert _apply("      word  3   ", spans) == "      word     "

    def test_a_page_without_mark_is_left_as_it_is(self):
        spans = [_span("some text", 56, 355)]
        assert _apply("some text 3", spans) == "some text 3"

    def test_a_digit_in_the_size_of_the_text_stays(self):
        spans = [_span("costs 3.5", 56, 355)]
        assert _apply("costs 3.5", spans) == "costs 3.5"

    def test_a_book_that_declares_no_mark_size_loses_no_digit(self):
        spans = [_span("word", 56, 355), _span("3", 100, 358, MARK_SIZE)]
        assert _apply("word3", spans, GeometryDeclaration()) == "word3"

    def test_a_line_without_geometry_is_left_as_it_is(self):
        spans = [_span("word", 56, 355), _span("3", 100, 358, MARK_SIZE)]
        assert _apply("word3\nanother line 4", spans) == "word\nanother line 4"

    def test_a_mark_on_a_line_made_of_two_geometry_lines_is_dropped(self):
        # the heading and the text that follows stand on two baselines, and the
        # alignment merges them back into the line of the text
        spans = [
            _span("end", 300, 700),
            _span("start", 56, 690),
            _span("7", 340, 703, MARK_SIZE),
        ]
        assert _apply("start end7", spans) == "start end"


class TestTheRuleOfThePackage:
    def test_it_is_a_rule_for_geometry(self):
        rule = FootnoteMarkIsDropped()
        assert isinstance(rule, TypoRuleForGeometry)
        assert rule.kind == "geometry"
        assert rule.configurable

    def test_the_listing_gives_its_kind(self):
        class _Info(StructuralInfoBase):
            pages_info = {}
            total_page_number = 1

        entries = {entry["slug"]: entry for entry in RuleListing(_Info()).entries()}
        assert entries[RULE_NAME]["kind"] == "geometry"


class _Holding(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({RULE_NAME})
    geometry = DECLARATION


class _HoldingWithoutMarks(_Holding):
    geometry = GeometryDeclaration()


class _NotHolding(_Holding):
    valid_rules = frozenset()


class TestTheRulesAreAppliedByTheExtractor:
    @staticmethod
    def _page(layout_text, fragments):
        page = MagicMock()

        def extract_text(extraction_mode=None, visitor_text=None):
            if visitor_text is not None:
                for text, x_pt, baseline, font_size in fragments:
                    visitor_text(
                        text,
                        [1, 0, 0, 1, 0, 0],
                        [1, 0, 0, 1, x_pt, baseline],
                        {"/BaseFont": "/Font"},
                        font_size,
                    )
                return ""
            return layout_text

        page.extract_text.side_effect = extract_text
        return page

    def _extract(self, structural_info_class, geometries=True):
        page = self._page(
            "mindfulness.3 This is it.",
            [
                ("mindfulness.", 56, 355, 10.0),
                ("3", 114, 358, 5.8),
                ("This is it.", 130, 355, 10.0),
            ],
        )
        reader = MagicMock()
        reader.pages = [page]
        return TextExtractor(
            reader,
            structural_info_class(),
            page_geometries=PageGeometryRegistry() if geometries else None,
        ).extract_all()

    def test_a_book_that_holds_the_rule_loses_its_marks(self):
        assert self._extract(_Holding) == {0: "mindfulness. This is it."}

    def test_a_book_that_does_not_hold_it_keeps_its_text(self):
        assert self._extract(_NotHolding) == {0: "mindfulness.3 This is it."}

    def test_nothing_acts_when_the_geometry_is_not_read(self):
        assert self._extract(_Holding, geometries=False) == {
            0: "mindfulness.3 This is it."
        }

    def test_a_rule_that_holds_without_a_declared_size_is_reported(self, caplog):
        with caplog.at_level("WARNING"):
            result = self._extract(_HoldingWithoutMarks)
        assert "declares no raised mark size" in caplog.text
        assert result == {0: "mindfulness.3 This is it."}

    def test_a_size_declared_by_an_override_is_a_declared_size(self, caplog):
        class _DeclaringByOverride(_HoldingWithoutMarks):
            geometry_overrides = {
                range(0, 10): {
                    "raised_mark_sizes_in_tenths": frozenset({MARK_SIZE}),
                    "raised_mark_maximum_offset": 4,
                }
            }

        with caplog.at_level("WARNING"):
            result = self._extract(_DeclaringByOverride)
        assert "declares no raised mark size" not in caplog.text
        assert result == {0: "mindfulness. This is it."}
