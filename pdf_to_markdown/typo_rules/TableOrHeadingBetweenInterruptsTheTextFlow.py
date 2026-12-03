from ..Model import Heading, Paragraph, Table, TopLevelChapter
from .TypoRule import TypoRule


class TableOrHeadingBetweenInterruptsTheTextFlow(TypoRule):
    """A table or a heading standing between two paragraphs interrupts the text
    flow: the two paragraphs are not merged, whatever the page break between them
    looks like (a sentence announcing a table, "... align:", is not continued by
    the paragraph that comments it).

    Implicit rule: a design choice of pdf-to-markdown, always true.

    Action site: ParagraphMerger.reconstitute_paragraphs_spreading_over_two_pages,
    which asks it before any merge rule. Trap: none, the rule only withholds a
    merge.
    """

    configurable = False

    def lies_between(
        self,
        top_level_chapter: TopLevelChapter,
        ending_paragraph: Paragraph,
        starting_paragraph: Paragraph,
    ) -> bool:
        """Whether a table (or a heading) comes in between two paragraphs (in
        reading order)."""
        ending_paragraph_seen = False
        for leaf in top_level_chapter.leaves_in_reading_order():
            if leaf is starting_paragraph:
                return False
            if leaf is ending_paragraph:
                ending_paragraph_seen = True
            elif ending_paragraph_seen and isinstance(leaf, (Table, Heading)):
                return True
        return False
