"""LevelBreaker for the levels that are not the top one: the text of a chapter goes
on in the sublevel that is open, and a name that ends a page is handed back to be
carried over to the next page (see DocumentBuilder.continue_chapter)."""

from pdf_to_markdown import (
    ExtractedPage,
    MesoChapter,
    PageLayout,
    SinglePatternSplitter,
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

NAME_PATTERN = SinglePatternSplitter(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+")


def _meso_chapter_factory(layout):
    meso_chapter = MesoChapter("", depth=3, label="Section")
    meso_chapter.page_layout = layout
    return meso_chapter


def _breaker(level, **options):
    return LevelBreaker(
        level=level,
        level_splitter=NAME_PATTERN,
        sublevel_factory=_meso_chapter_factory,
        sublevel_kind=MesoChapter,
        context=LevelBreakingContext(
            break_level_callback=options.pop(
                "break_level_callback", lambda level: None
            ),
            break_paragraphs_callback=options.pop(
                "break_paragraphs_callback", lambda level, contents: None
            ),
            level_page_rule=LevelIsOnItsPrintedPage(),
            name_rule=UppercaseNameSplitAcrossLinesIsOneWord(),
        ),
        **options,
    )


def _page(page_number, text):
    page = ExtractedPage(page_number, PageLayout(str(page_number), page_number), None)
    page.set_text(text)
    return page


class TestNameEndingTheText:
    def _break(self, carries_trailing_name_out):
        sub_chapter = MesoChapter("Sub", depth=2, label="SubChapter")
        content = TextWithLayout("Text.\n3. Gamma\n", PageLayout("v", 5))
        carried = _breaker(
            sub_chapter, carries_trailing_name_out=carries_trailing_name_out
        ).break_into_sublevels([content])
        return sub_chapter, carried

    def test_a_level_that_is_not_the_top_one_hands_the_name_back_with_its_page(self):
        sub_chapter, carried = self._break(carries_trailing_name_out=True)
        assert isinstance(carried, TextWithLayout)
        assert carried.text == "3. Gamma\n"
        assert carried.page_layout.page_number == 5
        assert not sub_chapter.get_sublevels()

    def test_the_top_level_does_not_carry_a_name_out(self):
        _, carried = self._break(carries_trailing_name_out=False)
        assert carried is None


class TestTextThatGoesOn:
    def _two_pages(self, **options):
        chapter = TopLevelChapter("Part")
        chapter.add_page(_page(3, "1. Alpha\nBody of alpha.\n"))
        chapter.add_page(_page(4, "The body of alpha goes on.\n"))
        return chapter, _breaker(chapter, **options)

    def test_it_goes_on_in_the_level_that_was_created(self):
        continued = []

        def continue_level(level, contents):
            continued.append((level.name, [content.text for content in contents]))

        chapter, breaker = self._two_pages(continue_callback=continue_level)
        breaker.break_into_sublevels()
        assert continued == [("Alpha", ["The body of alpha goes on.\n"])]

    def test_without_a_continue_callback_it_goes_to_the_paragraph_breaker(self):
        broken = []
        chapter, breaker = self._two_pages(
            break_paragraphs_callback=lambda level, contents: broken.append(
                (level.name, [content.text for content in contents])
            )
        )
        breaker.break_into_sublevels()
        assert broken == [("Alpha", ["The body of alpha goes on.\n"])]


class TestNameCarriedByADeeperLevel:
    """A deeper level (the one of the sections of a sub-chapter) hands back the name
    that ends a page: the level that holds it prepends it to the next text."""

    CARRIED = TextWithLayout("Section X", PageLayout("iv", 3))

    def _chapter(self, second_page_text):
        chapter = TopLevelChapter("Part")
        chapter.add_page(_page(3, "1. Alpha\nBody of alpha.\n"))
        chapter.add_page(_page(4, second_page_text))
        return chapter

    def test_the_next_text_starts_with_the_name_and_knows_its_page(self):
        continued = []
        breaker = _breaker(
            self._chapter("The text of section X.\n"),
            break_level_callback=lambda level: self.CARRIED,
            continue_callback=lambda level, contents: continued.extend(contents),
        )
        breaker.break_into_sublevels()
        (content,) = continued
        assert content.text == "Section X\nThe text of section X.\n"
        assert content.page_layout.page_number == 4
        assert content.name_page_layout.page_number == 3

    def test_a_next_page_that_starts_with_a_name_of_this_level_leaves_it_out(
        self, caplog
    ):
        chapter = self._chapter("2. Beta\nBody of beta.\n")
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            _breaker(
                chapter, break_level_callback=lambda level: self.CARRIED
            ).break_into_sublevels()
        assert "'Section X' ends a page but the next page starts with a name" in (
            caplog.text
        )
        assert [sublevel.name for sublevel in chapter.get_sublevels()] == [
            "Alpha",
            "Beta",
        ]

    def test_a_name_that_ends_the_last_page_of_the_top_level_is_left_out(self, caplog):
        chapter = TopLevelChapter("Part")
        chapter.add_page(_page(3, "1. Alpha\nBody of alpha.\n"))
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            carried = _breaker(
                chapter, break_level_callback=lambda level: self.CARRIED
            ).break_into_sublevels()
        assert carried is None
        assert "'Section X' ends the text of" in caplog.text
        assert "no text follows it: it is left out" in caplog.text
