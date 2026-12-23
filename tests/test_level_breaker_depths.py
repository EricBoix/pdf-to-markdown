"""BlockBreaker for the levels that are not the top one: the text of a chapter goes
on in the sublevel that is open, and a name that ends a page is handed back to be
carried over to the next page (see DocumentBlockBreaker.continue_chapter)."""

from pdf_to_markdown import PageLayout, SinglePatternSplitter
from pdf_to_markdown.TextWithLayout import TextWithLayout

from .fixtures.block_breaking import a_breaker, a_page, a_top_level_chapter, headings

NAME_PATTERN = SinglePatternSplitter(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+")


def _page(page_number, text):
    return a_page(page_number, text)


def _sub_chapter():
    """A sub-chapter (depth 2) of a top level chapter, as the sequence holds
    them."""
    sequence, chapter = a_top_level_chapter("Part")
    return sequence, sequence.open_heading("Sub", 2, "SubChapter", None)


def _breaker(sequence, level, sublevel_depth=3, **options):
    return a_breaker(
        sequence,
        level,
        NAME_PATTERN,
        sublevel_depth=sublevel_depth,
        sublevel_label="Section",
        **options,
    )


class TestNameEndingTheText:
    def _break(self, carries_trailing_name_out):
        sequence, sub_chapter = _sub_chapter()
        content = TextWithLayout("Text.\n3. Gamma\n", PageLayout("v", 5))
        carried = _breaker(
            sequence, sub_chapter, carries_trailing_name_out=carries_trailing_name_out
        ).break_into_sublevels([content])
        return sequence, carried

    def test_a_level_that_is_not_the_top_one_hands_the_name_back_with_its_page(self):
        sequence, carried = self._break(carries_trailing_name_out=True)
        assert isinstance(carried, TextWithLayout)
        assert carried.text == "3. Gamma\n"
        assert carried.page_layout.page_number == 5
        assert len(headings(sequence)) == 2

    def test_the_top_level_does_not_carry_a_name_out(self):
        _, carried = self._break(carries_trailing_name_out=False)
        assert carried is None


class TestTextThatGoesOn:
    def _two_pages(self, **options):
        sequence, chapter = a_top_level_chapter(
            "Part",
            _page(3, "1. Alpha\nBody of alpha.\n"),
            _page(4, "The body of alpha goes on.\n"),
        )
        return sequence, _breaker(sequence, chapter, sublevel_depth=2, **options)

    def test_it_goes_on_in_the_level_that_was_created(self):
        continued = []

        def continue_level(level, contents):
            continued.append(
                (sequence.heading(level).name, [content.text for content in contents])
            )

        sequence, breaker = self._two_pages(continue_callback=continue_level)
        breaker.break_into_sublevels()
        assert continued == [("Alpha", ["The body of alpha goes on.\n"])]

    def test_without_a_continue_callback_it_goes_to_the_paragraph_breaker(self):
        broken = []
        sequence, breaker = self._two_pages(
            break_paragraphs=lambda level, contents: broken.append(
                (sequence.heading(level).name, [content.text for content in contents])
            )
        )
        breaker.break_into_sublevels()
        assert broken == [("Alpha", ["The body of alpha goes on.\n"])]


class TestNameCarriedByADeeperLevel:
    """A deeper level (the one of the sections of a sub-chapter) hands back the name
    that ends a page: the level that holds it prepends it to the next text."""

    CARRIED = TextWithLayout("Section X", PageLayout("iv", 3))

    def _chapter(self, second_page_text):
        return a_top_level_chapter(
            "Part",
            _page(3, "1. Alpha\nBody of alpha.\n"),
            _page(4, second_page_text),
        )

    def _breaker(self, sequence, chapter, **options):
        return _breaker(
            sequence,
            chapter,
            sublevel_depth=2,
            break_level=lambda level, contents: self.CARRIED,
            **options,
        )

    def test_the_next_text_starts_with_the_name_and_knows_its_page(self):
        continued = []
        sequence, chapter = self._chapter("The text of section X.\n")
        self._breaker(
            sequence,
            chapter,
            continue_callback=lambda level, contents: continued.extend(contents),
        ).break_into_sublevels()
        (content,) = continued
        assert content.text == "Section X\nThe text of section X.\n"
        assert content.page_layout.page_number == 4
        assert content.name_page_layout.page_number == 3

    def test_a_next_page_that_starts_with_a_name_of_this_level_leaves_it_out(
        self, caplog
    ):
        sequence, chapter = self._chapter("2. Beta\nBody of beta.\n")
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            self._breaker(sequence, chapter).break_into_sublevels()
        assert "'Section X' ends a page but the next page starts with a name" in (
            caplog.text
        )
        assert [heading.name for heading in headings(sequence)[1:]] == [
            "Alpha",
            "Beta",
        ]

    def test_a_name_that_ends_the_last_page_of_the_top_level_is_left_out(self, caplog):
        sequence, chapter = a_top_level_chapter(
            "Part", _page(3, "1. Alpha\nBody of alpha.\n")
        )
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            carried = self._breaker(sequence, chapter).break_into_sublevels()
        assert carried is None
        assert "'Section X' ends the text of" in caplog.text
        assert "no text follows it: it is left out" in caplog.text
