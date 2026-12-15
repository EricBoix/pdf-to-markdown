"""The rule NonBreakingSpaceIsKept: a non-breaking space of the pdf is a space of
the text, whatever the layout mode of pypdf made of the fragments around it (see
TypoRuleForGeometry)."""

from pdf_to_markdown import (
    FragmentReader,
    GeometryBuilder,
    GeometryDeclaration,
    LineAligner,
    RuleListing,
    Span,
    StructuralInfoBase,
    TextExtractor,
    TypoRuleForGeometry,
)
from pdf_to_markdown.typo_rules import NonBreakingSpaceIsKept

BODY_SIZE = 100
RULE_NAME = "NonBreakingSpaceIsKept"
IDENTITY = [1, 0, 0, 1, 0, 0]


def _span(text, x_pt, baseline=355, size=BODY_SIZE):
    return Span(text, x_pt, baseline, size)


def _apply(page_text, spans):
    declaration = GeometryDeclaration()
    geometry = GeometryBuilder(declaration).build(spans)
    aligned_page = LineAligner().align(page_text, geometry, 0)
    return NonBreakingSpaceIsKept().apply_to_page(page_text, aligned_page, declaration)


class TestKeepingTheSpace:
    def test_fragments_set_at_the_same_x_get_their_space_back(self):
        # page 149 of Mastering the Core Teachings of the Buddha: the pdf gives
        # the same x to the three fragments and pypdf glues the words
        spans = [_span("I", 56.69), _span("\xa0", 56.69), _span("haven't found", 56.69)]
        assert _apply("Ihaven't found", spans) == "I haven't found"

    def test_a_non_breaking_space_inside_a_fragment(self):
        spans = [_span("I\xa0haven't", 56.69)]
        assert _apply("Ihaven't", spans) == "I haven't"

    def test_the_space_goes_where_the_letters_are_not_where_the_columns_are(self):
        spans = [_span("I\xa0", 56), _span("haven't", 56)]
        assert _apply("      Ihaven't", spans) == "      I haven't"

    def test_a_space_that_the_text_holds_is_not_doubled(self):
        spans = [_span("I", 56), _span("\xa0", 56), _span("am", 60)]
        assert _apply("I am", spans) == "I am"

    def test_the_lines_are_treated_one_by_one(self):
        spans = [
            _span("I", 56, 700),
            _span("\xa0", 56, 700),
            _span("see", 56, 700),
            _span("a line", 56, 686),
            _span("n.", 56, 672),
        ]
        assert _apply("Isee\na line\nn.", spans) == "I see\na line\nn."


class TestLeavingTheTextAlone:
    def test_a_non_breaking_space_at_the_end_of_a_line_adds_nothing(self):
        spans = [_span("word", 56), _span("\xa0", 90)]
        assert _apply("word", spans) == "word"

    def test_a_non_breaking_space_at_the_start_of_a_line_adds_nothing(self):
        spans = [_span("\xa0", 40), _span("word", 56)]
        assert _apply("word", spans) == "word"

    def test_a_line_without_non_breaking_space_is_left_as_it_is(self):
        spans = [_span("Ihaven't", 56)]
        assert _apply("Ihaven't", spans) == "Ihaven't"

    def test_a_line_that_the_spans_do_not_read_is_left_as_it_is(self):
        spans = [_span("I", 56), _span("\xa0", 56), _span("hear", 56)]
        assert _apply("Ihaven't", spans) == "Ihaven't"

    def test_a_line_without_geometry_is_left_as_it_is(self):
        spans = [_span("I", 56), _span("\xa0", 56), _span("see", 56)]
        assert _apply("Isee\nIhaven't", spans) == "I see\nIhaven't"


class TestTheFragmentReaderKeepsTheSpace:
    class _Page:
        def __init__(self, texts):
            self.texts = texts

        def extract_text(self, visitor_text):
            for text in self.texts:
                visitor_text(text, IDENTITY, [10, 0, 0, 10, 56, 219], None, 1.0)

    def test_a_fragment_holding_only_a_non_breaking_space_is_a_span(self):
        spans = FragmentReader().read(self._Page(["I", "\xa0", "haven't"]))
        assert [span.text for span in spans] == ["I", "\xa0", "haven't"]

    def test_a_blank_fragment_is_still_dropped(self):
        spans = FragmentReader().read(self._Page(["I", " ", "", "see"]))
        assert [span.text for span in spans] == ["I", "see"]


class TestTheRuleOfThePackage:
    def test_it_is_a_rule_for_geometry(self):
        rule = NonBreakingSpaceIsKept()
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


class _NotHolding(_Holding):
    valid_rules = frozenset()


class TestTheRuleIsHeldByTheDocument:
    def test_a_document_holding_the_rule_applies_it(self):
        assert [rule.name for rule in _Holding().geometry_rules()] == [RULE_NAME]

    def test_a_document_that_does_not_hold_it_does_not(self):
        assert _NotHolding().geometry_rules() == []

    def test_text_extractor_is_built_with_the_rule(self):
        extractor = TextExtractor(reader=None, structural_info=_Holding())
        assert [rule.name for rule in extractor._geometry_rules] == [RULE_NAME]
