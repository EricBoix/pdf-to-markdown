from dataclasses import replace

from .Errors import ConverterError
from .Flow import Block, Flow
from .HeadingBlock import HeadingBlock
from .PageLayout import PageLayout
from .ParagraphBlock import ParagraphBlock
from .TableBlock import TableBlock


class BlockSequence:
    """The blocks of a book, as the breaking of the levels makes them (see
    BlockBreaker): a list that is appended to in reading order, and frozen into a
    Flow at the end. It is what the tree was to the breaking, without the
    objects: a level is told by the index of its heading.

    Text goes on only in the levels that are open: the last top level chapter,
    and in it the last sub-chapter of each depth. A heading closes the levels
    that are as deep as it, or deeper; a block can only be added to an open
    level, which is the same as being added at the end of the sequence. The
    sequence answers the questions that the breaking asks of the levels it has
    made (the heading of a level, the last thing that a level holds), and
    reports a block put in a level that is not open (a mistake of the breaking).
    """

    def __init__(self) -> None:
        self._blocks: list[Block] = []
        # The indexes of the open headings, the one of depth 1 first
        self._open: list[int] = []
        # For each level, the index of the last block that it holds directly
        self._last_child: dict[int, int] = {}

    def open_heading(
        self,
        name: str,
        depth: int,
        label: str,
        layout: PageLayout | None,
        pages: tuple = (),
    ) -> int:
        """Append the heading of a level, held by the open level of the depth
        above (none for a top level chapter). The index of the heading."""
        if len(self._open) < depth - 1:
            raise ConverterError(
                f"The level {name!r} of depth {depth} has no open level of depth "
                f"{depth - 1} to stand in."
            )
        del self._open[depth - 1 :]
        index = len(self._blocks)
        if depth > 1:
            self._last_child[self._open[depth - 2]] = index
        self._blocks.append(HeadingBlock(0, name, depth, label, layout, pages))
        self._open.append(index)
        return index

    def heading(self, index: int) -> HeadingBlock:
        return self._blocks[index]

    def set_layout(self, index: int, layout: PageLayout) -> None:
        """Put a level on a page (a level is on the page of its name, which is
        known once its text is broken)."""
        self._blocks[index] = replace(self._blocks[index], page_layout=layout)

    def add_leaf(self, holder: int, block: ParagraphBlock | TableBlock) -> None:
        """Append a paragraph or a table to the open level of the index."""
        depth = self._blocks[holder].depth
        if self._open[depth - 1 : depth] != [holder]:
            raise ConverterError(
                f"A block is added to the level {self._blocks[holder].name!r}, "
                "which is no longer open."
            )
        self._last_child[holder] = len(self._blocks)
        self._blocks.append(block)

    def last_heading_held_by(self, holder: int) -> int | None:
        """The index of the heading of the sub-chapter that is the last thing the
        level holds, None when it holds nothing or its last element is a
        paragraph or a table."""
        index = self._last_child.get(holder)
        if index is None or not isinstance(self._blocks[index], HeadingBlock):
            return None
        return index

    def to_flow(self) -> Flow:
        """The blocks, with their ids given in reading order."""
        return Flow(
            tuple(replace(block, id=index) for index, block in enumerate(self._blocks))
        )
