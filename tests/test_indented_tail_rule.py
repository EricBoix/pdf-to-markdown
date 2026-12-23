"""The rule IndentedTailStartsParagraph: a first line indented against the rest of
its paragraph begins a new paragraph (see docs/rules_configurable.md). The texts
are those of the first book (annotation file of the indent spike)."""

import logging

import pytest

from pdf_to_markdown import (
    ExtractedPage,
    GeometryDeclaration,
    PageFirstLineIndentation,
    PageLayout,
    Paragraph,
    ParagraphMerger,
    Sentence,
    StructuralInfoBase,
    TopLevelChapter,
)
from pdf_to_markdown.typo_rules import (
    IndentedTailStartsParagraph,
    TypoRuleVerdict,
)

from .fixtures.flow_of import merged
from .fixtures.fixture_geometry import registry_of_indented_lines
from .fixtures.fixture_structural_info import DeclaresTheMergeRules

MINIMUM_INDENT_IN_POINTS = 5
INDENTED = PageFirstLineIndentation.of_lines(84, 72, MINIMUM_INDENT_IN_POINTS)
MARGIN = PageFirstLineIndentation.of_lines(72, 72, MINIMUM_INDENT_IN_POINTS)
BLOCK = PageFirstLineIndentation.of_lines(96, 96, MINIMUM_INDENT_IN_POINTS)
HANGING = PageFirstLineIndentation.of_lines(72, 96, MINIMUM_INDENT_IN_POINTS)
UNKNOWN = PageFirstLineIndentation.unknown()

HEAD_PAGE = 1
TAIL_PAGE = 2


def _sentence(text, page_number=HEAD_PAGE):
    return Sentence(text, PageLayout(page_number + 1, page_number))


class _StructuralInfoHoldingTheRule(DeclaresTheMergeRules, StructuralInfoBase):
    valid_rules = DeclaresTheMergeRules.valid_rules | {IndentedTailStartsParagraph.name}
    geometry = GeometryDeclaration(first_line_indent_in_points=MINIMUM_INDENT_IN_POINTS)
    pages_info = {}
    total_page_number = 3

    def holds_new_chapter(self, page_number):
        return False


class _StructuralInfoNotHoldingTheRule(DeclaresTheMergeRules, StructuralInfoBase):
    pages_info = {}
    total_page_number = 3

    def holds_new_chapter(self, page_number):
        return False


class TestVerdict:
    @pytest.mark.parametrize(
        "indentation,expected",
        [
            (INDENTED, TypoRuleVerdict.NEW_PARAGRAPH),
            (MARGIN, TypoRuleVerdict.NO_OPINION),
            (BLOCK, TypoRuleVerdict.NO_OPINION),
            (HANGING, TypoRuleVerdict.NO_OPINION),
            (UNKNOWN, TypoRuleVerdict.NO_OPINION),
            (None, TypoRuleVerdict.NO_OPINION),
        ],
    )
    def test_verdict_per_kind_of_indentation(self, indentation, expected):
        rule = IndentedTailStartsParagraph()
        assert (
            rule.verdict(
                _sentence("It ends."), _sentence("Next.", TAIL_PAGE), indentation
            )
            is expected
        )

    def test_the_rule_never_says_that_the_tail_continues(self):
        rule = IndentedTailStartsParagraph()
        for indentation in (INDENTED, MARGIN, BLOCK, HANGING, UNKNOWN, None):
            assert (
                rule.verdict(
                    _sentence("It goes on and"),
                    _sentence("on to the next.", TAIL_PAGE),
                    indentation,
                )
                is not TypoRuleVerdict.CONTINUES
            )


class TestTrap:
    def test_an_indented_lowercase_tail_after_an_unfinished_head_is_contradicting(self):
        rule = IndentedTailStartsParagraph()
        head = _sentence("five sensory minds corresponding to five physical")
        tail = _sentence("senses, there are in fact more than five.", TAIL_PAGE)
        assert rule.contradicted_by(head, tail, INDENTED)
        assert not rule.supported_by(head, tail, INDENTED)

    def test_an_indented_uppercase_tail_is_supported(self):
        rule = IndentedTailStartsParagraph()
        head = _sentence("Shortening Mind-Wandering and Extending Attention")
        tail = _sentence("You'll probably be surprised.", TAIL_PAGE)
        assert not rule.contradicted_by(head, tail, INDENTED)
        assert rule.supported_by(head, tail, INDENTED)

    def test_a_tail_without_indent_is_not_contradicting(self):
        rule = IndentedTailStartsParagraph()
        head = _sentence("It goes on and")
        tail = _sentence("on to the next.", TAIL_PAGE)
        assert not rule.contradicted_by(head, tail, MARGIN)
        assert not rule.contradicted_by(head, tail, None)


def _paragraph(page_number, *sentence_texts):
    paragraph = Paragraph(PageLayout(page_number + 1, page_number))
    for sentence_text in sentence_texts:
        paragraph.add_sublevel(_sentence(sentence_text, page_number))
    paragraph.renumber_sublevels()
    return paragraph


def _merge(
    head_text,
    tail_text,
    tail_page_lines,
    structural_info_class=_StructuralInfoHoldingTheRule,
):
    """The paragraphs of a chapter after the merge of the paragraphs cut by the
    page break, the first lines of the page of the tail being tail_page_lines."""
    page_geometries = registry_of_indented_lines(TAIL_PAGE, tail_page_lines)
    chapter = TopLevelChapter("Chapter")
    for page_number in (HEAD_PAGE, TAIL_PAGE):
        chapter.add_page(
            ExtractedPage(page_number, PageLayout(page_number + 1, page_number), None)
        )
    chapter.add_sublevel(_paragraph(HEAD_PAGE, head_text))
    chapter.add_sublevel(_paragraph(TAIL_PAGE, tail_text))
    chapter.renumber_sublevels()
    merger = ParagraphMerger(structural_info_class(), page_geometries=page_geometries)
    return merged(merger, "merge_paragraphs", chapter).get_chapters()[0].get_sublevels()


class TestParagraphsAcrossAPageBreak:
    @pytest.mark.parametrize(
        "head_text,tail_text,tail_page_lines",
        [
            # 116->117: the title of a dropped illustration, then the body text
            (
                "Shortening Mind-Wandering and Extending Attention",
                "You'll probably be surprised at how quickly your practice moves.",
                [
                    "   You'll probably be surprised at how quickly your practice",
                    "moves along.",
                ],
            ),
            # 370->371
            (
                "Meditation on Dependent Arising",
                "For a more complex example involving thought, let's look.",
                [
                    "   For a more complex example involving thought, let's look",
                    "at one.",
                ],
            ),
        ],
    )
    def test_an_indented_tail_after_an_unfinished_head_is_not_merged(
        self, head_text, tail_text, tail_page_lines
    ):
        sublevels = _merge(head_text, tail_text, tail_page_lines)
        assert len(sublevels) == 2
        assert sublevels[1].get_sentences()[0].text == tail_text

    def test_the_same_page_break_is_merged_when_the_rule_is_not_held(self):
        sublevels = _merge(
            "Shortening Mind-Wandering and Extending Attention",
            "You'll probably be surprised at how quickly your practice moves.",
            [
                "   You'll probably be surprised at how quickly your practice",
                "moves along.",
            ],
            _StructuralInfoNotHoldingTheRule,
        )
        assert len(sublevels) == 1

    def test_a_wrapped_note_line_above_a_numbered_note_is_merged(self):
        # 503->504: the last line of an endnote, indented by a hanging indent
        sublevels = _merge(
            "11. Although we follow tradition, five sensory minds corresponding "
            "to five physical",
            "senses, there are in fact more than five.",
            [
                "   senses, there are in fact more than five.",
                "12. A sense-percept is the result.",
            ],
        )
        assert len(sublevels) == 1

    def test_an_indented_lowercase_tail_after_an_unfinished_head_is_warned_about(
        self, caplog
    ):
        # A wrapped line indented against the line below it, which is no note
        with caplog.at_level(logging.WARNING, logger="pdf_to_markdown"):
            sublevels = _merge(
                "Five sensory minds corresponding to five physical",
                "senses, there are in fact more than five.",
                ["   senses, there are in fact more than five.", "and more lines."],
            )
        assert len(sublevels) == 1
        assert "IndentedTailStartsParagraph" in caplog.text
        assert "contradicts it" in caplog.text

    def test_an_uppercase_wrapped_endnote_line_is_merged(self):
        # An endnote cut by the page break, whose wrapped line starts with a
        # capital and stands above the next numbered note
        sublevels = _merge(
            "29. Mental pleasure as happiness is the defining characteristic of "
            "third jhana, and in all but the deepest of the",
            "Deep jhanas, there is some degree of physical pleasure as well.",
            [
                "   Deep jhanas, there is some degree of physical pleasure as well.",
                "30. Another note starts here.",
            ],
        )
        assert len(sublevels) == 1

    def test_a_cut_list_item_with_a_block_indent_is_merged(self):
        # 295->296
        sublevels = _merge(
            "Tranquility (passadhi), and equanimity (upekkha)",
            "--are now fully established.",
            ["      --are now fully established.", "      Persistence of samatha"],
        )
        assert len(sublevels) == 1

    @pytest.mark.parametrize(
        "tail_page_lines",
        [
            # 36->37: a block indent (an implicit list), a finished head
            ["      Mastery: Subtle distractions have almost entirely", "      gone."],
            # a margin start
            ["Mastery: Subtle distractions have almost entirely", "gone."],
        ],
    )
    def test_a_finished_head_and_an_uppercase_tail_stay_split(self, tail_page_lines):
        sublevels = _merge(
            "Or other potential distractions.",
            "Mastery: Subtle distractions have almost entirely gone.",
            tail_page_lines,
        )
        assert len(sublevels) == 2

    def test_a_tail_whose_line_is_not_found_is_decided_by_the_other_rules(self):
        sublevels = _merge(
            "It goes on and", "on to the next page.", ["something else entirely"]
        )
        assert len(sublevels) == 1
