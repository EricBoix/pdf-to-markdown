"""A table between two paragraphs interrupts the text flow."""

from pdf_to_markdown import (
    FlowSentence,
    PageLayout,
    ParagraphBlock,
    ParagraphKind,
    TableBlock,
)
from pdf_to_markdown.typo_rules import TableBetweenInterruptsTheTextFlow


def _table(identifier, page_number):
    return TableBlock(
        identifier,
        "a table",
        None,
        False,
        (("a",),),
        PageLayout(page_number + 1, page_number),
        1,
    )


def _paragraph(identifier, page_number, text):
    layout = PageLayout(page_number + 1, page_number)
    return ParagraphBlock(
        identifier, ParagraphKind.PARAGRAPH, (FlowSentence(text, layout),), layout, 1
    )


class TestLiesBetween:
    rule = TableBetweenInterruptsTheTextFlow()

    def test_two_paragraphs_in_a_row_have_nothing_between_them(self):
        ending = _paragraph(0, 1, "An unfinished")
        starting = _paragraph(1, 2, "sentence.")
        assert not self.rule.lies_between([ending, starting], ending, starting)

    def test_a_table_between_two_paragraphs_interrupts_the_flow(self):
        ending = _paragraph(0, 1, "An unfinished")
        starting = _paragraph(2, 2, "sentence.")
        assert self.rule.lies_between(
            [ending, _table(1, 1), starting], ending, starting
        )

    def test_a_table_before_the_ending_paragraph_does_not_count(self):
        ending = _paragraph(1, 1, "An unfinished")
        starting = _paragraph(2, 2, "sentence.")
        assert not self.rule.lies_between(
            [_table(0, 0), ending, starting], ending, starting
        )
