"""The evidence that a conversion gives about a typographic rule."""

import json

import pytest

from pdf_to_markdown import (
    ConverterError,
    ExtractedPage,
    PageBreakSeen,
    PageLayout,
    Paragraph,
    ParagraphMerger,
    RuleRecommendation,
    Sentence,
    StructuralInfoBase,
    TopLevelChapterOfParagraphs,
)

from .fixtures.fixture_structural_info import DeclaresTheMergeRules


def _sentence(text, page_number):
    return Sentence(text, PageLayout(page_number + 1, page_number))


def _break(head_text, tail_text, head_page=3):
    return PageBreakSeen(
        _sentence(head_text, head_page), _sentence(tail_text, head_page + 1)
    )


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({"LowercaseTailContinues"})


PAGE_BREAKS = [
    _break("It was a long", "and quiet night."),  # lowercase tail, unfinished head
    _break("The night ended.", "and then it began."),  # lowercase tail after a finish
    _break("The night ended.", "Morning came."),  # no opinion of the rule
]


def _recommendation(page_breaks=PAGE_BREAKS):
    return RuleRecommendation(_Declaring(), page_breaks)


class TestMergeRule:
    evidence = _recommendation().for_rule("LowercaseTailContinues")

    def test_the_page_breaks_where_the_rule_has_an_opinion_are_counted(self):
        assert self.evidence["evaluable"] is True
        assert self.evidence["page_breaks"] == 3
        assert self.evidence["applies"] == 2
        assert self.evidence["verdicts"] == {"continues": 2}

    def test_a_page_break_that_looks_wrong_to_the_rule_contradicts_it(self):
        assert self.evidence["supported"] == 1
        assert self.evidence["contradicted"] == 1

    def test_an_example_shows_both_sides_of_the_page_break_and_their_pages(self):
        example = self.evidence["contradicted_examples"][0]
        assert example["head_end"] == "The night ended."
        assert example["tail_start"] == "and then it began."
        assert example["head_page"] == {"reader": 4, "pdf": 4}
        assert example["tail_page"] == {"reader": 5, "pdf": 5}

    def test_the_declared_status_of_the_rule_comes_with_the_evidence(self):
        assert self.evidence["status"] == "holds"
        other = _recommendation().for_rule("UnpunctuatedHeadContinues")
        assert other["status"] == "unknown"

    def test_the_examples_are_limited(self):
        many = [_break("It was a long", "and quiet night.") for _ in range(20)]
        evidence = _recommendation(many).for_rule("LowercaseTailContinues")
        assert evidence["supported"] == 20
        assert (
            len(evidence["supported_examples"]) == RuleRecommendation.MAXIMUM_EXAMPLES
        )

    def test_the_evidence_is_json(self):
        assert json.loads(_recommendation().to_json("LowercaseTailContinues"))[
            "slug"
        ] == ("LowercaseTailContinues")


class TestRulesThatCannotBeCounted:
    def test_an_implicit_rule_says_that_there_is_nothing_to_recommend(self):
        evidence = _recommendation().for_rule("HeadingIsOnItsPrintedPage")
        assert evidence["evaluable"] is False
        assert "always holds" in evidence["reason"]

    def test_a_rule_folding_characters_points_to_the_warnings(self):
        evidence = _recommendation().for_rule("DiacriticsFoldToBaseLetters")
        assert evidence["evaluable"] is False
        assert evidence["kind"] == "character"
        assert "warnings" in evidence["reason"]

    def test_a_rule_with_a_trap_of_its_own_points_to_the_warnings(self):
        evidence = _recommendation().for_rule("CaptionIsSetInACaptionFont")
        assert evidence["evaluable"] is False
        assert "warning" in evidence["reason"]

    def test_an_unknown_slug_is_an_error(self):
        with pytest.raises(ConverterError, match="Unknown typographic rule"):
            _recommendation().for_rule("NoSuchRule")


class _MergingStructuralInfo(DeclaresTheMergeRules, StructuralInfoBase):
    pages_info = {}
    total_page_number = 3


def test_the_merger_records_the_page_breaks_it_asks_the_rules_about():
    chapter = TopLevelChapterOfParagraphs("Chapter")
    for page_number in (1, 2):
        chapter.add_page(
            ExtractedPage(page_number, PageLayout(page_number + 1, page_number), None)
        )
    for page_number, text in ((1, "An unfinished"), (2, "sentence.")):
        paragraph = Paragraph(PageLayout(page_number + 1, page_number))
        paragraph.add_sublevel(_sentence(text, page_number))
        paragraph.renumber_sublevels()
        chapter.add_sublevel(paragraph)
    chapter.renumber_sublevels()
    merger = ParagraphMerger(_MergingStructuralInfo())
    merger.reconstitute_paragraphs_spreading_over_two_pages(chapter)
    assert [(seen.head.text, seen.tail.text) for seen in merger.page_breaks_seen] == [
        ("An unfinished", "sentence.")
    ]
