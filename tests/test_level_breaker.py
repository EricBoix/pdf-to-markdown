"""LevelBreaker and the parts a splitter cuts the text of a level into."""

import dataclasses

import pytest

from pdf_to_markdown import (
    ExtractedPage,
    PageLayout,
    Part,
    PartKind,
    SinglePatternSplitter,
    MesoChapter,
    TopLevelChapter,
)
from pdf_to_markdown.LevelBreaker import (
    LevelBreaker,
    LevelBreakingContext,
    TextWithLayout,
)
from pdf_to_markdown.typo_rules import (
    LevelIsOnItsPrintedPage,
    UppercaseNameSplitAcrossLinesIsOneWord,
)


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
    top_level_chapter = TopLevelChapter("Part One")
    page_layout = PageLayout("iv", 3)
    page = ExtractedPage(3, page_layout, None)
    page.set_text("Introduction without a name.\n1. Alpha\nThe body of alpha.")
    top_level_chapter.add_page(page)

    broken_paragraph_contents = []

    def sub_chapter_factory(layout):
        sub_chapter = MesoChapter("")
        sub_chapter.page_layout = layout
        return sub_chapter

    LevelBreaker(
        level=top_level_chapter,
        level_splitter=SinglePatternSplitter(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+"),
        sublevel_factory=sub_chapter_factory,
        context=LevelBreakingContext(
            break_level_callback=lambda level: None,
            break_paragraphs_callback=lambda level, contents: (
                broken_paragraph_contents.extend(contents)
            ),
            level_page_rule=LevelIsOnItsPrintedPage(),
            name_rule=UppercaseNameSplitAcrossLinesIsOneWord(),
        ),
    ).break_into_sublevels()

    assert len(broken_paragraph_contents) == 1
    content = broken_paragraph_contents[0]
    assert isinstance(content, TextWithLayout)
    assert content.text == "Introduction without a name.\n"
    assert content.page_layout.page_number == 3
    assert content.page_layout.reader_page_number == "iv"
    assert [sub_chapter.name for sub_chapter in top_level_chapter.get_sublevels()] == [
        "Alpha"
    ]


class TestNameEndingAPage:
    """A sub-chapter name that is the last line of a page is printed on that page,
    whereas the text it names starts on the next one (LevelIsOnItsPrintedPage)."""

    def _break_two_pages(self, level_page_rule=None):
        top_level_chapter = TopLevelChapter("Part One")
        first_page = ExtractedPage(3, PageLayout("iv", 3), None)
        first_page.set_text("1. Alpha\nBody of alpha.\n2. Beta\n")
        second_page = ExtractedPage(4, PageLayout("v", 4), None)
        second_page.set_text("Body of beta.\n")
        top_level_chapter.add_page(first_page)
        top_level_chapter.add_page(second_page)

        pages_of_the_text_of_the_levels = {}

        def sub_chapter_factory(layout):
            sub_chapter = MesoChapter("")
            sub_chapter.page_layout = layout
            return sub_chapter

        def break_level(level):
            # What the paragraphs of the level are made of (see
            # LevelBreaker.break_into_sublevels): the layout of the level holds
            # the page of its text
            pages_of_the_text_of_the_levels[level.name] = level.page_layout.page_number

        LevelBreaker(
            level=top_level_chapter,
            level_splitter=SinglePatternSplitter(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+"),
            sublevel_factory=sub_chapter_factory,
            context=LevelBreakingContext(
                break_level_callback=break_level,
                break_paragraphs_callback=lambda level, contents: None,
                level_page_rule=level_page_rule or LevelIsOnItsPrintedPage(),
                name_rule=UppercaseNameSplitAcrossLinesIsOneWord(),
            ),
        ).break_into_sublevels()
        return top_level_chapter, pages_of_the_text_of_the_levels

    def test_the_sub_chapter_is_on_the_page_where_its_name_is_printed(self):
        top_level_chapter, _ = self._break_two_pages()
        alpha, beta = top_level_chapter.get_sublevels()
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

        top_level_chapter, _ = self._break_two_pages(RuleKeepingThePageOfTheText())
        _, beta = top_level_chapter.get_sublevels()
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
    top_level_chapter = TopLevelChapter("Part One")
    page = ExtractedPage(3, PageLayout("iv", 3), None)
    page.set_text("1. MINDFUL\nNESSOFTHEINTERCONNECTEDBODY\n\nThe body of the name.")
    top_level_chapter.add_page(page)

    def sub_chapter_factory(layout):
        sub_chapter = MesoChapter("")
        sub_chapter.page_layout = layout
        return sub_chapter

    LevelBreaker(
        level=top_level_chapter,
        level_splitter=SinglePatternSplitter(r"\d+\. [A-Z\n]+\n\n", r"[A-Z\n]+"),
        sublevel_factory=sub_chapter_factory,
        context=LevelBreakingContext(
            break_level_callback=lambda level: None,
            break_paragraphs_callback=lambda level, contents: None,
            level_page_rule=LevelIsOnItsPrintedPage(),
            name_rule=UppercaseNameSplitAcrossLinesIsOneWord(),
        ),
    ).break_into_sublevels()

    assert [sub_chapter.name for sub_chapter in top_level_chapter.get_sublevels()] == [
        "MINDFULNESSOFTHEINTERCONNECTEDBODY"
    ]
    assert "MINDFULNESSOFTHEINTERCONNECTEDBODY" in caplog.text
