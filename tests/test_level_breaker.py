"""BlockBreaker and the parts a splitter cuts the text of a level into."""

import dataclasses

import pytest

from pdf_to_markdown import (
    PageLayout,
    Part,
    PartKind,
    SinglePatternSplitter,
)
from pdf_to_markdown.TextWithLayout import TextWithLayout
from pdf_to_markdown.typo_rules import LevelIsOnItsPrintedPage

from .fixtures.block_breaking import a_breaker, a_page, a_top_level_chapter, headings


def test_part_is_a_value():
    assert Part(PartKind.TABLE, "TABLE 1") == Part(PartKind.TABLE, "TABLE 1")
    assert Part(PartKind.TABLE, "TABLE 1") != Part(PartKind.CAPTION, "TABLE 1")
    assert Part(PartKind.PARAGRAPH, "Text.").kind is PartKind.PARAGRAPH
    assert Part(PartKind.PARAGRAPH, "Text.").text == "Text."


def test_part_cannot_be_modified():
    part = Part(PartKind.PARAGRAPH, "Text.")
    with pytest.raises(dataclasses.FrozenInstanceError):
        part.text = "Other text."


def test_text_before_the_first_sub_chapter_is_given_to_the_paragraph_breaker():
    """A top level chapter may start with text that no sub-chapter name precedes: it
    gets paragraphs of its own, from the text and the layout of its page."""
    sequence, chapter = a_top_level_chapter(
        "Part One",
        a_page(
            3,
            "Introduction without a name.\n1. Alpha\nThe body of alpha.",
            reader_page_number="iv",
        ),
    )
    broken_paragraph_contents = []

    a_breaker(
        sequence,
        chapter,
        SinglePatternSplitter(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+"),
        break_paragraphs=lambda level, contents: (
            broken_paragraph_contents.extend(contents)
        ),
    ).break_into_sublevels()

    assert len(broken_paragraph_contents) == 1
    content = broken_paragraph_contents[0]
    assert isinstance(content, TextWithLayout)
    assert content.text == "Introduction without a name.\n"
    assert content.page_layout.page_number == 3
    assert content.page_layout.reader_page_number == "iv"
    assert [heading.name for heading in headings(sequence)[1:]] == ["Alpha"]


class TestNameEndingAPage:
    """A sub-chapter name that is the last line of a page is printed on that page,
    whereas the text it names starts on the next one (LevelIsOnItsPrintedPage)."""

    def _break_two_pages(self, level_page_rule=None):
        sequence, chapter = a_top_level_chapter(
            "Part One",
            a_page(3, "1. Alpha\nBody of alpha.\n2. Beta\n", reader_page_number="iv"),
            a_page(4, "Body of beta.\n", reader_page_number="v"),
        )
        pages_of_the_text_of_the_levels = {}

        def break_level(level, contents):
            # What the paragraphs of the level are made of (see
            # BlockBreaker.break_into_sublevels): the layout of the level holds
            # the page of its text
            heading = sequence.heading(level)
            pages_of_the_text_of_the_levels[heading.name] = (
                heading.page_layout.page_number
            )

        a_breaker(
            sequence,
            chapter,
            SinglePatternSplitter(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+"),
            break_level=break_level,
            level_page_rule=level_page_rule,
        ).break_into_sublevels()
        return sequence, pages_of_the_text_of_the_levels

    def test_the_sub_chapter_is_on_the_page_where_its_name_is_printed(self):
        sequence, _ = self._break_two_pages()
        _, alpha, beta = headings(sequence)
        assert (alpha.name, alpha.page_layout.page_number) == ("Alpha", 3)
        assert (beta.name, beta.page_layout.page_number) == ("Beta", 3)
        assert beta.page_layout.reader_page_number == "iv"

    def test_its_text_is_still_broken_with_the_page_it_is_printed_on(self):
        _, pages_of_the_text_of_the_levels = self._break_two_pages()
        assert pages_of_the_text_of_the_levels == {"Alpha": 3, "Beta": 4}

    def test_the_page_of_the_level_is_the_decision_of_the_rule(self):
        class RuleKeepingThePageOfTheText(LevelIsOnItsPrintedPage):
            def page_of_level(self, name_layout, text_layout):
                return text_layout

        sequence, _ = self._break_two_pages(RuleKeepingThePageOfTheText())
        _, _, beta = headings(sequence)
        assert beta.page_layout.page_number == 4

    def test_the_rule_warns_about_a_level_that_is_not_on_the_page_of_its_name(
        self, caplog
    ):
        class RuleKeepingThePageOfTheText(LevelIsOnItsPrintedPage):
            def page_of_level(self, name_layout, text_layout):
                return text_layout

        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            self._break_two_pages(RuleKeepingThePageOfTheText())
        assert "does not hold" in caplog.text
        assert "not on the page of its name" in caplog.text

    def test_the_rule_is_silent_when_the_level_is_on_the_page_of_its_name(self, caplog):
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            self._break_two_pages()
        assert "does not hold" not in caplog.text


def test_a_glued_word_that_no_title_has_is_reported(caplog):
    """Rule UppercaseNameSplitAcrossLinesIsOneWord (its trap): the name is glued
    and the warning names it."""
    caplog.set_level("WARNING", logger="pdf_to_markdown")
    sequence, chapter = a_top_level_chapter(
        "Part One",
        a_page(
            3,
            "1. MINDFUL\nNESSOFTHEINTERCONNECTEDBODY\n\nThe body of the name.",
            reader_page_number="iv",
        ),
    )

    a_breaker(
        sequence,
        chapter,
        SinglePatternSplitter(r"\d+\. [A-Z\n]+\n\n", r"[A-Z\n]+"),
    ).break_into_sublevels()

    assert [heading.name for heading in headings(sequence)[1:]] == [
        "MINDFULNESSOFTHEINTERCONNECTEDBODY"
    ]
    assert "MINDFULNESSOFTHEINTERCONNECTEDBODY" in caplog.text
