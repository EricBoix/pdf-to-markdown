"""Tests for the chapter-name normalization pipeline stage.

Chapter names are raw strings extracted directly from PDF pages. The rules
applied here (mid-uppercase-word newline collapse, diacritic folding, etc.)
must NOT be applied at the sentence level, where newlines have different
semantics.
"""

import pytest

from pdf_to_markdown import TextSanitizer
from pdf_to_markdown.typo_rules import (
    DiacriticsFoldToBaseLetters,
    SmileyGlyphsFoldToAnEmoticon,
    UppercaseNameSplitAcrossLinesIsOneWord,
)

FOLDING_RULES = [DiacriticsFoldToBaseLetters(), SmileyGlyphsFoldToAnEmoticon()]
NAME_RULE = UppercaseNameSplitAcrossLinesIsOneWord()

from .fixtures.text_examples import CHAPTER_NAME_EXAMPLES


@pytest.mark.parametrize("raw_name,expected", CHAPTER_NAME_EXAMPLES)
def test_normalize_chapter_name(raw_name, expected):
    assert (
        TextSanitizer.normalize_chapter_name(raw_name, NAME_RULE, FOLDING_RULES)
        == expected
    )


def test_normalize_chapter_name_mid_word_uppercase_collapse():
    # A PDF renderer sometimes breaks a single word across lines when both
    # neighbours are uppercase letters (e.g. "AWAK\nENING" → "AWAKENING").
    # This collapse is context-specific to chapter names.
    assert TextSanitizer.normalize_chapter_name("AWAK\nENING", NAME_RULE) == "AWAKENING"


def test_normalize_chapter_name_inter_word_newline_becomes_space():
    # A newline between two words in a chapter title is a visual line-break,
    # not a word-join — it must become a space.
    assert TextSanitizer.normalize_chapter_name("The\nWay", NAME_RULE) == "The Way"


def test_normalize_chapter_name_uppercase_word_then_capitalized_word():
    # An uppercase word followed on the next line by a merely capitalized word
    # (e.g. "FIRST INTERLUDE\nConscious Experience") is a line-break between
    # words, not a mid-word split: it must become a space.
    assert (
        TextSanitizer.normalize_chapter_name(
            "FIRST INTERLUDE\nConscious Experience", NAME_RULE
        )
        == "FIRST INTERLUDE Conscious Experience"
    )


def test_normalize_chapter_name_mixed_split_and_diacritic():
    # Both rules apply in sequence: mid-word collapse then diacritic fold.
    # ā (U+0101, Pali macron-a) precedes the split; W and K are ASCII uppercase.
    assert (
        TextSanitizer.normalize_chapter_name("āWAK\nENING", NAME_RULE, FOLDING_RULES)
        == "aWAKENING"
    )


class TestUppercaseNameSplitAcrossLinesIsOneWord:
    def test_a_word_split_by_a_newline_is_glued(self):
        assert NAME_RULE.join("GET\nTING STARTED") == "GETTING STARTED"

    def test_a_trap_reports_a_glued_word_longer_than_any_word_of_a_title(self):
        assert NAME_RULE.contradicted_by("MINDFUL\nNESSOFTHEINTERCONNECTEDBODY") == [
            "MINDFULNESSOFTHEINTERCONNECTEDBODY"
        ]

    def test_a_trap_is_silent_on_the_words_of_a_title(self):
        assert NAME_RULE.contradicted_by("AWAK\nENING OF THE MIND") == []
