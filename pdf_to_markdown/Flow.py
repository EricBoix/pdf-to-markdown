from dataclasses import dataclass

from .HeadingBlock import HeadingBlock
from .PageRecord import PageRecord
from .ParagraphBlock import ParagraphBlock
from .TableBlock import TableBlock

Block = HeadingBlock | ParagraphBlock | TableBlock


@dataclass(frozen=True)
class Flow:
    """The blocks of a book in reading order, and what the converter has to say
    about its pages (see PageRecord): the value that the passes that reshape a
    document take and give (see docs/design_flow.md).

    The hierarchy is carried by depths, not by nesting: a heading holds the blocks
    that follow it up to the next block whose depth is not deeper than its own (a
    paragraph or a table has the depth of the level that holds it, 0 for the
    document).

    The ids of the blocks (see HeadingBlock.id) are given in reading order and never
    reused. The elements that a record is anchored to (PageRecord.before and
    after) are told by the id of their block."""

    blocks: tuple[Block, ...] = ()
    page_records: tuple[PageRecord, ...] = ()

    def holder_indexes(self) -> tuple[int | None, ...]:
        """For each block, the index of the block that holds it: the nearest
        heading before it that is shallower (for a heading) or as deep as the
        level it stands in (for a paragraph or a table). None for what the
        document itself holds."""
        holders: list[int | None] = []
        # The open headings, as (depth, index), the deepest last
        open_headings: list[tuple[int, int]] = []
        for index, block in enumerate(self.blocks):
            holder_depth = (
                block.depth - 1 if isinstance(block, HeadingBlock) else block.depth
            )
            while open_headings and open_headings[-1][0] > holder_depth:
                open_headings.pop()
            holders.append(open_headings[-1][1] if open_headings else None)
            if isinstance(block, HeadingBlock):
                open_headings.append((block.depth, index))
        return tuple(holders)
