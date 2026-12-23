from ..Flow import Block
from ..ParagraphBlock import ParagraphBlock
from ..TableBlock import TableBlock
from .TypoRule import TypoRule


class TableBetweenInterruptsTheTextFlow(TypoRule):
    """A table standing between two paragraphs interrupts the text
    flow: the two paragraphs are not merged, whatever the page break between them
    looks like (a sentence announcing a table, "... align:", is not continued by
    the paragraph that comments it).

    Implicit rule: a design choice of pdf-to-markdown, always true.

    Action site: ParagraphMerger.merge_paragraphs,
    which asks it before any merge rule. Trap: none, the rule only withholds a
    merge.
    """

    configurable = False

    def lies_between(
        self,
        blocks: list[Block],
        ending_paragraph: ParagraphBlock,
        starting_paragraph: ParagraphBlock,
    ) -> bool:
        """Whether a table comes in between two paragraphs (in reading order), the
        blocks being those of a top level chapter of a flow."""
        ending_paragraph_seen = False
        for block in blocks:
            if block.id == starting_paragraph.id:
                return False
            if block.id == ending_paragraph.id:
                ending_paragraph_seen = True
            elif ending_paragraph_seen and isinstance(block, TableBlock):
                return True
        return False
