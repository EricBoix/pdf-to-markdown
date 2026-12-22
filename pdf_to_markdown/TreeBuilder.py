from .Flow import Flow
from .HeadingBlock import HeadingBlock
from .Model import (
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    DocumentHierarchicalLevel,
    MesoChapter,
    Paragraph,
    Sentence,
    Table,
    TopLevelChapter,
)
from .PageRecord import PageRecord
from .ParagraphBlock import ParagraphBlock, ParagraphKind
from .TableBlock import TableBlock


class TreeBuilder:
    """Builds the tree of a document from a flow (see Flow), the other end of
    FlowReader: the levels, paragraphs, sentences and tables that the blocks
    stand for, in the hierarchy that their depths tell.

    The numbers and the placements of the lists are not part of a flow: they are
    set by the passes that run on the final tree (see Numbering, ListAnnotationPass).
    """

    _PARAGRAPH_CLASSES = {
        ParagraphKind.PARAGRAPH: Paragraph,
        ParagraphKind.BLOCKQUOTE: BlockQuoteParagraph,
        ParagraphKind.BOX: BoxParagraph,
        ParagraphKind.CAPTION: CaptionParagraph,
    }

    @classmethod
    def fill(cls, document: DocumentHierarchicalLevel, flow: Flow) -> list[PageRecord]:
        """Replace what the document holds by the levels of the flow, and return
        the page records of the flow, anchored to the elements that were built
        (an anchor that is not the id of a block is returned as it is)."""
        document.sublevels = None
        # The open levels, from the document down: the depth of each, and it
        open_levels: list[tuple[int, DocumentHierarchicalLevel]] = [(0, document)]
        elements: dict[int, object] = {}
        for block in flow.blocks:
            if isinstance(block, HeadingBlock):
                holder_depth = block.depth - 1
            else:
                holder_depth = block.depth
            while len(open_levels) > 1 and open_levels[-1][0] > holder_depth:
                open_levels.pop()
            element = cls._element_of(block)
            open_levels[-1][1].add_sublevel(element)
            elements[block.id] = element
            if isinstance(block, HeadingBlock):
                open_levels.append((block.depth, element))
        return [
            PageRecord(
                record.kind,
                record.page_layout,
                record.note,
                cls._anchor(record.before, elements),
                cls._anchor(record.after, elements),
            )
            for record in flow.page_records
        ]

    @staticmethod
    def _anchor(anchor: object | None, elements: dict[int, object]) -> object | None:
        if isinstance(anchor, int):
            return elements.get(anchor, anchor)
        return anchor

    @classmethod
    def _element_of(cls, block) -> object:
        if isinstance(block, HeadingBlock):
            if block.depth == TopLevelChapter.depth:
                chapter = TopLevelChapter(block.name, block.label)
                chapter.pages = list(block.pages)
            else:
                chapter = MesoChapter(block.name, block.depth, block.label)
            chapter.page_layout = block.page_layout
            return chapter
        if isinstance(block, ParagraphBlock):
            paragraph = cls._PARAGRAPH_CLASSES[block.kind](block.page_layout)
            for flow_sentence in block.sentences:
                sentence = Sentence(
                    flow_sentence.text,
                    flow_sentence.page_layout,
                    flow_sentence.line_end_after_words,
                )
                sentence.dropped_footnote_marks = flow_sentence.dropped_footnote_marks
                paragraph.add_sublevel(sentence)
            paragraph.text = " ".join(sentence.text for sentence in block.sentences)
            paragraph.is_one_printed_line = block.is_one_printed_line
            return paragraph
        if isinstance(block, TableBlock):
            return Table(
                block.page_layout,
                block.name,
                block.caption,
                block.has_column_headings,
                [list(row) for row in block.rows],
            )
        raise TypeError(f"{type(block).__name__} is no block.")
