"""A table or a heading between two paragraphs interrupts the text flow."""

from pdf_to_markdown import (
    Heading,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapterOfParagraphs,
)
from pdf_to_markdown.typo_rules import TableOrHeadingBetweenInterruptsTheTextFlow


def _paragraph(chapter, page_number, text):
    paragraph = Paragraph(PageLayout(page_number + 1, page_number))
    paragraph.add_sublevel(Sentence(text, PageLayout(page_number + 1, page_number)))
    paragraph.renumber_sublevels()
    chapter.add_sublevel(paragraph)
    return paragraph


class TestLiesBetween:
    rule = TableOrHeadingBetweenInterruptsTheTextFlow()

    def test_two_paragraphs_in_a_row_have_nothing_between_them(self):
        chapter = TopLevelChapterOfParagraphs("Chapter")
        ending = _paragraph(chapter, 1, "An unfinished")
        starting = _paragraph(chapter, 2, "sentence.")
        assert not self.rule.lies_between(chapter, ending, starting)

    def test_a_heading_between_two_paragraphs_interrupts_the_flow(self):
        chapter = TopLevelChapterOfParagraphs("Chapter")
        ending = _paragraph(chapter, 1, "An unfinished")
        chapter.add_sublevel(Heading(PageLayout(2, 1), "A heading"))
        starting = _paragraph(chapter, 2, "sentence.")
        assert self.rule.lies_between(chapter, ending, starting)

    def test_a_heading_before_the_ending_paragraph_does_not_count(self):
        chapter = TopLevelChapterOfParagraphs("Chapter")
        chapter.add_sublevel(Heading(PageLayout(1, 0), "A heading"))
        ending = _paragraph(chapter, 1, "An unfinished")
        starting = _paragraph(chapter, 2, "sentence.")
        assert not self.rule.lies_between(chapter, ending, starting)
