from collections.abc import Sequence

from pdf_to_markdown import (
    Block,
    Flow,
    FlowSentence,
    HeadingBlock,
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    PageRecord,
    Paragraph,
    ParagraphBlock,
    ParagraphKind,
    Table,
    TableBlock,
    TopLevelChapter,
)
from pdf_to_markdown.Model import ChapterLevel, DocumentHierarchicalLevel


class FlowReader:
    """Reads a built document as a flow (see Flow): the blocks of its levels, in
    reading order, and the page records, anchored by the ids of the blocks.

    A test aid: the tests of the passes that work on a flow build the documents
    they start from as trees (a few paragraphs by hand) and read them with it. No
    code of the package does: the blocks are made without a tree (see
    BlockBreaker). The document is left as it is; with TreeBuilder, the tree that
    goes in is the one that comes out.
    """

    # The classes of paragraphs, most specific first
    _KINDS = (
        (BlockQuoteParagraph, ParagraphKind.BLOCKQUOTE),
        (BoxParagraph, ParagraphKind.BOX),
        (CaptionParagraph, ParagraphKind.CAPTION),
        (Paragraph, ParagraphKind.PARAGRAPH),
    )

    @classmethod
    def read(
        cls,
        document: DocumentHierarchicalLevel,
        page_records: Sequence[PageRecord] = (),
    ) -> Flow:
        """The flow of the document. A record whose anchor (the element that it
        stands next to) is not an element of the document keeps its anchor as it
        is: it is as unplaceable in the flow as it was in the tree."""
        blocks: list[Block] = []
        ids: dict[int, int] = {}
        cls._read_level(document, 0, blocks, ids)
        records = tuple(
            PageRecord(
                record.kind,
                record.page_layout,
                record.note,
                ids.get(id(record.before), record.before),
                ids.get(id(record.after), record.after),
            )
            for record in page_records
        )
        return Flow(tuple(blocks), records)

    @classmethod
    def _read_level(
        cls,
        level: DocumentHierarchicalLevel,
        depth: int,
        blocks: list[Block],
        ids: dict[int, int],
    ) -> None:
        """Read the sublevels of a level that stands at the depth."""
        for sublevel in level.get_sublevels() or []:
            block_id = len(blocks)
            ids[id(sublevel)] = block_id
            if isinstance(sublevel, ChapterLevel):
                blocks.append(
                    HeadingBlock(
                        block_id,
                        sublevel.name,
                        sublevel.depth,
                        sublevel.label,
                        sublevel.page_layout,
                        (
                            tuple(sublevel.pages)
                            if isinstance(sublevel, TopLevelChapter)
                            else ()
                        ),
                    )
                )
                cls._read_level(sublevel, sublevel.depth, blocks, ids)
            elif isinstance(sublevel, Paragraph):
                blocks.append(
                    ParagraphBlock(
                        block_id,
                        cls.kind_of(sublevel),
                        tuple(
                            FlowSentence(
                                sentence.text,
                                sentence.page_layout,
                                sentence.line_end_after_words,
                                sentence.dropped_footnote_marks,
                            )
                            for sentence in sublevel.get_sentences() or []
                        ),
                        sublevel.page_layout,
                        depth,
                        sublevel.is_one_printed_line,
                    )
                )
            elif isinstance(sublevel, Table):
                blocks.append(
                    TableBlock(
                        block_id,
                        sublevel.name,
                        sublevel.caption,
                        sublevel.has_column_headings,
                        tuple(tuple(row) for row in sublevel.rows),
                        sublevel.page_layout,
                        depth,
                    )
                )
            else:
                raise TypeError(
                    f"{type(sublevel).__name__} found among the sublevels of "
                    f"{level.name!r}: it has no block."
                )

    @classmethod
    def kind_of(cls, paragraph: Paragraph) -> ParagraphKind:
        """The kind of a paragraph of the model."""
        for model_class, kind in cls._KINDS:
            if isinstance(paragraph, model_class):
                return kind
        raise TypeError(f"{type(paragraph).__name__} is no kind of paragraph.")
