from dataclasses import replace
from itertools import count

from .Flow import Block, Flow
from .HeadingBlock import HeadingBlock
from .ImplicitListAnnotator import ImplicitListAnnotator, ImplicitListSpan
from .ImplicitListPlacement import ImplicitListRole
from .ParagraphBlock import ParagraphBlock, ParagraphKind


class ImplicitListItemArranger:
    """Arranges the paragraphs of the implicit lists of a level so that each item
    is one paragraph, once the paragraphs are final (the page breaks are still to
    come):

    - the paragraphs that hold several items of a list that declares it are cut
      (see ImplicitListGluedItemsDeclaration): a sentence of a paragraph of the
      span of the list that starts an item starts a paragraph of its own;
    - the paragraphs that go on with the item above them (a hanging indent cuts
      an item in several paragraphs, see ImplicitListRole.CONTINUATION) are merged
      into it: the lines of the item are then broken as the lines of a paragraph
      are, and the page breaks inside it are written as page breaks inside an
      item.

    HEURISTIC. Failure mode of the cuts: a sentence inside an item that happens
    to start like another item is cut from it. The declarations tell the items
    apart as much as they can (see ImplicitListAnnotator).
    """

    def __init__(self, annotator: ImplicitListAnnotator) -> None:
        self._annotator = annotator

    def arrange(self, flow: Flow) -> Flow:
        """The flow whose paragraphs are arranged, at every level under a top level
        chapter (what the document itself holds is left as it is). The flow given
        is left as it is.

        A paragraph that is cut keeps its id on its first part: the parts that
        follow have new ids, that no other block has had. A paragraph that is
        merged into the item above it is gone with its id, and the records that
        were anchored to it are anchored to nothing."""
        holders = flow.holder_indexes()
        held: dict[int | None, list[int]] = {}
        for index, holder in enumerate(holders):
            held.setdefault(holder, []).append(index)
        new_ids = count(max((block.id for block in flow.blocks), default=-1) + 1)
        blocks = self._arranged_under(None, flow, held, new_ids)
        return Flow(tuple(blocks), flow.page_records)

    def _arranged_under(
        self, holder: int | None, flow: Flow, held: dict, new_ids
    ) -> list[Block]:
        """The blocks held by the holder (the document for None) and under them,
        arranged: the paragraphs of each level, the sublevels after their heading."""
        indexes = held.get(holder, [])
        children = [flow.blocks[index] for index in indexes]
        if holder is not None:
            children = self._arranged_level(children, new_ids)
        index_of_heading = {
            flow.blocks[index].id: index
            for index in indexes
            if isinstance(flow.blocks[index], HeadingBlock)
        }
        blocks: list[Block] = []
        for child in children:
            blocks.append(child)
            if isinstance(child, HeadingBlock):
                blocks.extend(
                    self._arranged_under(
                        index_of_heading[child.id], flow, held, new_ids
                    )
                )
        return blocks

    def _arranged_level(self, children: list[Block], new_ids) -> list[Block]:
        """The blocks that a level holds directly, arranged."""
        if not any(self._is_arranged(child) for child in children):
            return children
        return self._merge_continuations(self._cut_glued_items(children, new_ids))

    @staticmethod
    def _is_arranged(block: Block) -> bool:
        """Whether a block is a paragraph that may hold items: of the running text
        or of a box (a list of steps), no caption nor quotation."""
        return isinstance(block, ParagraphBlock) and block.kind in (
            ParagraphKind.PARAGRAPH,
            ParagraphKind.BOX,
        )

    @staticmethod
    def _entries_of(children: list[Block]) -> list[tuple | None]:
        """What the ImplicitListAnnotator is told about each block: the (text, page
        number, is one printed line) of a paragraph (a caption stands apart from
        the running text, items included), None for any other block."""
        return [
            (
                (
                    child.markdown_text,
                    child.page_layout.page_number,
                    child.is_one_printed_line,
                )
                if isinstance(child, ParagraphBlock)
                and child.kind is not ParagraphKind.CAPTION
                else None
            )
            for child in children
        ]

    def _cut_glued_items(self, children: list[Block], new_ids) -> list[Block]:
        spans = self._annotator.find_spans(self._entries_of(children))
        arranged = list(children)
        # From the last paragraph to the first one: cutting a paragraph shifts
        # the ones that follow it.
        for index in reversed(range(len(children))):
            block = children[index]
            if not self._is_arranged(block):
                continue
            enclosing = [span for span in spans if span.holds(index)]
            if not enclosing:
                continue
            innermost = max(enclosing, key=lambda span: span.first_index)
            if innermost.cuts_paragraphs:
                arranged[index : index + 1] = self._cut(block, innermost, new_ids)
        return arranged

    def _cut(
        self, block: ParagraphBlock, span: ImplicitListSpan, new_ids
    ) -> list[ParagraphBlock]:
        """The block cut before each of its sentences, but the first, that starts
        an item: the first part is the block itself (its id, its layout, its
        flags), the others are paragraphs of the running text of the page where
        they start."""
        cuts = [
            position
            for position in range(1, len(block.sentences))
            if self._annotator.starts_an_item_in(
                span,
                block.sentences[position].text,
                block.sentences[position].page_layout.page_number,
            )
        ]
        if not cuts:
            return [block]
        bounds = cuts + [len(block.sentences)]
        return [replace(block, sentences=block.sentences[: cuts[0]])] + [
            ParagraphBlock(
                next(new_ids),
                ParagraphKind.PARAGRAPH,
                block.sentences[first:after_last],
                block.sentences[first].page_layout,
                block.depth,
            )
            for first, after_last in zip(cuts, bounds[1:])
        ]

    def _merge_continuations(self, children: list[Block]) -> list[Block]:
        """The blocks whose paragraphs that go on with the item above them are
        merged into it."""
        placements = self._annotator.heuristic_annotate(self._entries_of(children))
        merged: list[Block] = []
        item_position: int | None = None
        for child, placement in zip(children, placements):
            if placement.role is ImplicitListRole.ITEM:
                merged.append(child)
                item_position = len(merged) - 1
            elif (
                placement.role is ImplicitListRole.CONTINUATION
                and item_position is not None
                and self._is_arranged(merged[item_position])
                and isinstance(child, ParagraphBlock)
                and merged[item_position].kind is child.kind
            ):
                item = merged[item_position]
                # (The original indentation of the line is dropped: the line is
                # placed on the item, not at its original column)
                merged[item_position] = replace(
                    item,
                    sentences=item.sentences
                    + tuple(
                        replace(sentence, text=sentence.text.lstrip())
                        for sentence in child.sentences
                    ),
                )
            else:
                merged.append(child)
                item_position = None
        return merged
