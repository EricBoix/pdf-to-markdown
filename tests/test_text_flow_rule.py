"""A table between two paragraphs interrupts the text flow."""

from pdf_to_markdown import (
    PageLayout,
    Paragraph,
    Sentence,
    Table,
    TopLevelChapter,
)
from pdf_to_markdown.typo_rules import TableBetweenInterruptsTheTextFlow


def _table(page_number):
    return Table(
        PageLayout(page_number + 1, page_number), "a table", None, False, [["a"]]
    )


def _paragraph(chapter, page_number, text):
    paragraph = Paragraph(PageLayout(page_number + 1, page_number))
    paragraph.add_sublevel(Sentence(text, PageLayout(page_number + 1, page_number)))
    paragraph.renumber_sublevels()
    chapter.add_sublevel(paragraph)
    return paragraph


class TestLiesBetween:
    rule = TableBetweenInterruptsTheTextFlow()

    def test_two_paragraphs_in_a_row_have_nothing_between_them(self):
        chapter = TopLevelChapter("Chapter")
        ending = _paragraph(chapter, 1, "An unfinished")
        starting = _paragraph(chapter, 2, "sentence.")
        assert not self.rule.lies_between(chapter, ending, starting)

    def test_a_table_between_two_paragraphs_interrupts_the_flow(self):
        chapter = TopLevelChapter("Chapter")
        ending = _paragraph(chapter, 1, "An unfinished")
        chapter.add_sublevel(_table(1))
        starting = _paragraph(chapter, 2, "sentence.")
        assert self.rule.lies_between(chapter, ending, starting)

    def test_a_table_before_the_ending_paragraph_does_not_count(self):
        chapter = TopLevelChapter("Chapter")
        chapter.add_sublevel(_table(0))
        ending = _paragraph(chapter, 1, "An unfinished")
        starting = _paragraph(chapter, 2, "sentence.")
        assert not self.rule.lies_between(chapter, ending, starting)
