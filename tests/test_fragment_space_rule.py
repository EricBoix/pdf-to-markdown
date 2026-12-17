"""The rule FragmentSpaceIsKept: a space that the pdf sets as a fragment of its
own (plain or non-breaking) is a space of the text, whatever the layout mode of
pypdf made of the fragments around it (see TypoRuleForGeometry)."""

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
from pdf_to_markdown.typo_rules import FootnoteMarkIsDropped, FragmentSpaceIsKept

BODY_SIZE = 100
RULE_NAME = "FragmentSpaceIsKept"
IDENTITY = [1, 0, 0, 1, 0, 0]


def _span(text, x_pt, baseline=355, size=BODY_SIZE):
    return Span(text, x_pt, baseline, size)


def _apply(page_text, spans):
    declaration = GeometryDeclaration()
    geometry = GeometryBuilder(declaration).build(spans)
    aligned_page = LineAligner().align(page_text, geometry, 0)
    return FragmentSpaceIsKept().apply_to_page(page_text, aligned_page, declaration)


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


class TestKeepingThePlainSpaceOfALigature:
    def test_the_space_before_a_ligature_gets_back(self):
        # page 88: ' ' and 'fl' are set at the same x, the layout text glues them
        spans = [
            _span("see those angels", 147.5),
            _span(" ", 286.5),
            _span("fl", 286.5),
            _span("oating through", 286.5),
        ]
        assert (
            _apply("see those angelsfloating through", spans)
            == "see those angels floating through"
        )

    def test_the_space_before_a_ligature_after_an_italic_title(self):
        # page 345: "Udana" is set in italics, the plain space precedes "fi"
        spans = [
            _span("by the ", 56.7),
            _span("Udana", 151.9),
            _span(" ", 179.2),
            _span("fi", 179.2),
            _span("ts very well", 179.2),
        ]
        assert (
            _apply("by the Udanafits very well", spans) == "by the Udana fits very well"
        )

    def test_the_space_between_an_initial_and_its_text(self):
        # the initial of a chapter is on a baseline of its own
        spans = [
            _span("I", 56.1, 395),
            _span(" ", 65.7, 408),
            _span("suppose that", 66.9, 408),
        ]
        assert _apply("Isuppose that", spans) == "I suppose that"

    def test_a_space_that_the_text_holds_is_not_doubled(self):
        spans = [_span("angels", 56), _span(" ", 100), _span("fl", 100)]
        assert _apply("angels fl", spans) == "angels fl"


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

    def test_a_fragment_holding_only_a_plain_space_is_a_span(self):
        spans = FragmentReader().read(self._Page(["angels", " ", "fl"]))
        assert [span.text for span in spans] == ["angels", " ", "fl"]

    def test_an_empty_or_line_break_fragment_is_still_dropped(self):
        spans = FragmentReader().read(self._Page(["I", "\n", "", "see"]))
        assert [span.text for span in spans] == ["I", "see"]


class TestTheRuleOfThePackage:
    def test_it_is_a_rule_for_geometry(self):
        rule = FragmentSpaceIsKept()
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


MARK_SIZE = 58
FOOTNOTE_DECLARATION = GeometryDeclaration(
    baseline_tolerance=3,
    raised_mark_sizes_in_tenths=frozenset({MARK_SIZE}),
    raised_mark_maximum_offset=4,
)


def _the_rules_in_turn(rules, page_text, spans):
    geometry = GeometryBuilder(FOOTNOTE_DECLARATION).build(spans)
    aligned_page = LineAligner().align(page_text, geometry, 0)
    for rule in rules:
        page_text = rule.apply_to_page(page_text, aligned_page, FOOTNOTE_DECLARATION)
    return page_text


class TestAFootnoteMarkOnTheLine:
    """Page 90: "the Abhidhamma1 section of the Pali canon", the mark is a raised
    fragment and each word after it is set with its own space."""

    SPANS = [
        _span("the Abhidhamma", 56, 355),
        Span("1", 140, 358, MARK_SIZE),
        _span(" ", 146, 355),
        _span("section", 146, 355),
        _span(" ", 190, 355),
        _span("of", 190, 355),
    ]
    TEXT = "the Abhidhamma1section of"

    def test_the_rule_applied_before_the_mark_is_dropped_keeps_the_words_apart(self):
        rules = [FragmentSpaceIsKept(), FootnoteMarkIsDropped()]
        assert _the_rules_in_turn(rules, self.TEXT, self.SPANS) == (
            "the Abhidhamma section of"
        )

    def test_a_line_that_another_rule_rewrote_is_left_as_it_is(self):
        # the alignment stands for the line as the layout text had it
        rules = [FootnoteMarkIsDropped(), FragmentSpaceIsKept()]
        assert _the_rules_in_turn(rules, self.TEXT, self.SPANS) == (
            "the Abhidhamma" + "section of"
        )

    def test_the_register_applies_the_rule_before_the_mark_is_dropped(self):
        class _Info(StructuralInfoBase):
            pages_info = {}
            total_page_number = 1
            valid_rules = frozenset({RULE_NAME, "FootnoteMarkIsDropped"})
            geometry = FOOTNOTE_DECLARATION

        names = [rule.name for rule in _Info().geometry_rules()]
        assert names.index(RULE_NAME) < names.index("FootnoteMarkIsDropped")
