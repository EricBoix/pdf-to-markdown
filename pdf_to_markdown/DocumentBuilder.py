from .Model import (
    TopLevelChapter,
    MesoChapter,
    DocumentHierarchicalLevel,
    DocumentHierarchicalRoot,
    Paragraph,
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    Sentence,
    Table,
)
from .ConversionSettings import ConversionSettings
from .Numbering import Numbering
from .PageInfo import PageInfo
from .PageLayout import PageLayout
from .PageNote import PageNote
from .PageRecord import PageRecord
from .StructuralInfoBase import StructuralInfoBase
from .DiagnosticsReporter import DiagnosticsReporter
from .DroppedFootnoteMark import DroppedFootnoteMark
from .DroppedFootnoteMarkPlacer import DroppedFootnoteMarkPlacer
from .DocumentBreaker import DocumentBreaker
from .Errors import ConverterError
from .LevelBreaker import (
    ContentWithLayout,
    LevelBreaker,
    LevelBreakingContext,
    TextWithLayout,
)
from .ParagraphMerger import ParagraphMerger
from .ImplicitListAnnotator import ImplicitListAnnotator
from .ImplicitListItemArranger import ImplicitListItemArranger
from .ListAnnotationPass import ListAnnotationPass
from .BlockquoteDeduplicator import BlockquoteDeduplicator
from .PagePlacer import PagePlacer
from .PageBreakSeen import PageBreakSeen
from .BlockMaker import BlockMaker
from .DocumentBlockBreaker import DocumentBlockBreaker
from .FlowReader import FlowReader
from .SectionDropper import SectionDropper
from .TreeBuilder import TreeBuilder
from .FontBlockMarker import FontBlockMarker
from .TableRegistry import TableRegistry
from .typo_rules import (
    BlockquoteRepeatingParagraphIsDropped,
    ReadingOrderIsLineOrder,
    IllustrationRepeatingBodyIsDropped,
    LevelIsOnItsPrintedPage,
    UppercaseNameSplitAcrossLinesIsOneWord,
)


class _SilentDiagnostics(DiagnosticsReporter):
    """Reports nothing (see DocumentBuilder._check_the_blocks_made_without_a_tree)."""

    def warn(self, message: str) -> None:
        pass

    def debug(self, message: str) -> None:
        pass


class DocumentBuilder:
    """Builds document hierarchy by breaking levels into sublevels."""

    def __init__(
        self,
        pdf_filename,
        document: DocumentHierarchicalRoot,
        structural_info: StructuralInfoBase,
        settings: ConversionSettings,
        diagnostics: DiagnosticsReporter | None = None,
    ) -> None:
        """:param settings: what the construction is given, complete (see
        ConversionSettings): the registry that keeps the geometry of the pages
        is the one of the settings, the passes and the list annotation read it
        from there."""
        if settings.page_geometries is None:
            raise ConverterError(
                "The settings of a DocumentBuilder hold the registry that keeps "
                "the geometry of the pages (page_geometries)."
            )
        self.pdf_filename = pdf_filename
        self.document = document
        self.structural_info = structural_info
        self.settings = settings
        structural_info.check_level_declarations()
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        # The tables cut out of the pages while this document is built: they
        # belong to this document only, not to the structural information.
        self._table_registry = TableRegistry()
        # The geometry of the pages, aligned with the lines of their text: the
        # rules that look at fonts and sizes read it (the blocks set in a caption
        # font are marked when the text reaches the paragraphs)
        self._page_geometries = settings.page_geometries
        self._font_block_marker = FontBlockMarker(
            structural_info,
            self._page_geometries,
            diagnostics=self._diagnostics,
        )
        self._paragraph_merger = ParagraphMerger(
            structural_info,
            diagnostics=self._diagnostics,
            page_geometries=self._page_geometries,
        )
        self._block_maker = BlockMaker(structural_info, diagnostics=self._diagnostics)
        self._section_dropper = SectionDropper(
            structural_info, diagnostics=self._diagnostics
        )
        # The records of the sections dropped (the markdown tells where)
        self._section_records: list[PageRecord] = []
        # The records of the blockquotes dropped
        self._blockquote_records: list[PageRecord] = []
        self._blockquote_deduplicator = BlockquoteDeduplicator(
            rule=structural_info.rule_if_holds(
                BlockquoteRepeatingParagraphIsDropped.name
            ),
            diagnostics=self._diagnostics,
        )
        # The paragraphs of the implicit lists: one paragraph per item
        self._implicit_list_item_arranger = ImplicitListItemArranger(
            ImplicitListAnnotator(
                structural_info.implicit_list_declarations, self._page_geometries
            )
        )
        # The footnote marks dropped from the text of the pages (see
        # DroppedFootnoteMarkPlacer)
        self._dropped_footnote_marks: list[DroppedFootnoteMark] = []
        # What was dropped from the pages, as notes of the markdown (see PageNote)
        self._page_notes: list[PageNote] = []
        self._page_placer = PagePlacer(
            reading_order_rule=structural_info.rule_if_holds(
                ReadingOrderIsLineOrder.name
            ),
            diagnostics=self._diagnostics,
        )

    def page_breaks_seen(self) -> list[PageBreakSeen]:
        """The page breaks where the typographic rules were asked whether a page
        continues the paragraph of the page before (once the document is built)."""
        return self._paragraph_merger.page_breaks_seen

    def _for_each_top_level_chapter(self, step) -> None:
        """Apply one pass of the construction of the document (a method that takes
        a top level chapter) to each top level chapter, in reading order."""
        for top_level_chapter in self.document.get_chapters():
            step(top_level_chapter)

    def build_document(self) -> None:
        """Build the Document object out of converter extracted chapters."""
        self.break_document_into_chapters()
        self._for_each_top_level_chapter(self.break_level)
        self._check_the_blocks_made_without_a_tree()
        self._font_block_marker.report_runs_never_read()
        # The passes that reshape the document work on one flow of blocks (see
        # Flow, and docs/design_flow.md): the document is read once, each pass
        # gives the flow that the next one takes, and the tree is built once
        # from what is left. The records that the passes make (the sections and
        # the blockquotes dropped) are anchored to the ids of the blocks, and come
        # back anchored to the elements that are built.
        # Dropping the sections first prevents a paragraph from being glued to
        # the text of a dropped section.
        flow = self._section_dropper.drop(FlowReader.read(self.document))
        section_record_count = len(flow.page_records)
        # The blockquotes first: when a paragraph is merged the blockquotes
        # between its halves are moved, they must then be whole.
        flow = self._paragraph_merger.merge_blockquotes(flow)
        flow = self._paragraph_merger.merge_captions(flow)
        flow = self._paragraph_merger.merge_paragraphs(flow)
        # Once the paragraphs spreading over two pages are reconstituted the
        # blockquotes repeating a paragraph can be told apart.
        flow = self._blockquote_deduplicator.drop(flow)
        # One paragraph per item of the implicit lists (the paragraphs are final:
        # the page breaks are still to come).
        flow = self._implicit_list_item_arranger.arrange(flow)
        # The rules that act on the whole document (e.g. the repair of the words
        # that the typesetter cut with a hyphen: the vocabulary of the whole book
        # is the evidence).
        for document_rule in self.structural_info.document_rules():
            flow = document_rule.apply_to_flow(flow, self._diagnostics)
        # Last of all: the text of the sentences is final, the footnote marks
        # that were dropped from the text can be recorded in them.
        flow = DroppedFootnoteMarkPlacer(self._diagnostics).place(
            flow, self._dropped_footnote_marks
        )
        records = TreeBuilder.fill(self.document, flow)
        self._section_records = records[:section_record_count]
        self._blockquote_records = records[section_record_count:]
        # Last, once the order of the text is final: the page breaks stand
        # between what is on different pages.
        self.document.page_plan = self._page_placer.place(
            self.document,
            [
                *self._left_out_page_records(),
                *self._blockquote_records,
                *self._section_records,
                *self._page_notes_of_the_pages_kept(),
            ],
        )
        # The document is final: tell each paragraph its place in the lists, for
        # the writing of the markdown.
        ListAnnotationPass(self.settings).annotate(self.document)
        # The document is final, and nothing read a number before: one pass
        # numbers it.
        Numbering.apply(self.document)

    def _check_the_blocks_made_without_a_tree(self) -> None:
        """Temporary (move 7b of docs/design_level_breaking.md): the levels are
        broken a second time, into blocks without a tree, and the two flows must
        be equal, block for block (ids, depths, kinds, sentences, layouts, pages).
        Removed with the breaking into a tree (move 7c)."""
        flow_of_the_tree = FlowReader.read(self.document)
        flow_without_a_tree = DocumentBlockBreaker(
            self.structural_info,
            self._block_maker,
            self._table_registry,
            self._font_block_marker,
            # (The second breaking says nothing that the first did not)
            diagnostics=_SilentDiagnostics(),
        ).break_chapters(self.document.get_chapters())
        if flow_of_the_tree.blocks == flow_without_a_tree.blocks:
            return
        blocks_of_the_tree = flow_of_the_tree.blocks
        blocks_without_a_tree = flow_without_a_tree.blocks
        first_difference = next(
            (
                index
                for index, (of_the_tree, without_a_tree) in enumerate(
                    zip(blocks_of_the_tree, blocks_without_a_tree)
                )
                if of_the_tree != without_a_tree
            ),
            min(len(blocks_of_the_tree), len(blocks_without_a_tree)),
        )
        raise ConverterError(
            f"The blocks made without a tree differ from those of the tree: "
            f"{len(blocks_of_the_tree)} against {len(blocks_without_a_tree)} "
            f"blocks, the first difference at block {first_difference}:\n"
            f"  of the tree:      {blocks_of_the_tree[first_difference:first_difference + 1]}\n"
            f"  without the tree: {blocks_without_a_tree[first_difference:first_difference + 1]}"
        )

    def _left_out_page_records(self) -> list[PageRecord]:
        """The pages that the converter dropped have no element: each, whether the
        book flags it with drop_page or the rule IllustrationRepeatingBodyIsDropped
        dropped it, leaves a note in the place of its marker. The record of each of
        them, in the order of the pages."""
        illustration_rule = self.structural_info.rule_if_holds(
            IllustrationRepeatingBodyIsDropped.name
        )
        pages_dropped_by_rules = self.structural_info.pages_dropped_by_rules()
        return [
            PageRecord.left_out_page(
                PageLayout(
                    self.structural_info.convert_to_logical_page_number(page_number),
                    page_number,
                ),
                (
                    illustration_rule.NOTE
                    if page_number in pages_dropped_by_rules
                    else PageInfo.DROPPED_PAGE_NOTE
                ),
            )
            for page_number in range(self.structural_info.total_page_number)
            if self.structural_info.page_is_dropped(page_number)
        ]

    def break_document_into_chapters(self) -> None:
        """Break the pages of the pdf document into top level chapters."""
        document_breaker = DocumentBreaker(
            self.pdf_filename,
            self.document,
            self.structural_info,
            self._table_registry,
            diagnostics=self._diagnostics,
            page_geometries=self._page_geometries,
        )
        document_breaker.break_document_into_chapters()
        self._dropped_footnote_marks = document_breaker.dropped_footnote_marks
        self._page_notes = document_breaker.page_notes

    def _page_notes_of_the_pages_kept(self) -> list[PageRecord]:
        """The record of what was dropped from the pages that stay in the
        document, in the order of the pages (the note of a page that was dropped
        is the one of the page)."""
        return [
            PageRecord.page_note(
                PageLayout(
                    self.structural_info.convert_to_logical_page_number(
                        page_note.page_number
                    ),
                    page_note.page_number,
                ),
                page_note.what,
            )
            for page_note in sorted(
                self._page_notes, key=lambda page_note: page_note.page_number
            )
            if not self.structural_info.page_is_dropped(page_note.page_number)
        ]

    def break_paragraph_into_sentences(self, paragraph: Paragraph) -> None:
        if paragraph.text is None:
            raise ConverterError(
                "Error: trying to break a paragraph into sentences but "
                "the paragraph text is None."
            )
        # (The line ends of the printed text are kept for a book that holds the
        # rule VerseLineEndsAreKept: see BlockMaker.sentences.)
        kind = FlowReader.kind_of(paragraph)
        for flow_sentence in self._block_maker.sentences(
            paragraph.text, paragraph.page_layout, kind
        ):
            paragraph.add_sublevel(
                Sentence(
                    flow_sentence.text,
                    flow_sentence.page_layout,
                    flow_sentence.line_end_after_words,
                )
            )

    def break_table(self, table: Table) -> None:
        """A table is not broken into sentences: its cell texts are sanitized."""

        sanitize_cell = BlockMaker.sanitized_cell
        table.rows = [[sanitize_cell(cell) for cell in row] for row in table.rows]
        if table.caption:
            table.caption = sanitize_cell(table.caption)

    def _name_rule(self) -> UppercaseNameSplitAcrossLinesIsOneWord:
        """The implicit rule UppercaseNameSplitAcrossLinesIsOneWord (always true),
        from the rules of the structural information."""
        return self.structural_info.rule_register.get(
            "UppercaseNameSplitAcrossLinesIsOneWord"
        )

    def _level_page_rule(self) -> LevelIsOnItsPrintedPage:
        """The implicit rule LevelIsOnItsPrintedPage (always true), from the
        rules of the structural information."""
        return self.structural_info.rule_register.get("LevelIsOnItsPrintedPage")

    def _level_breaking_context(self) -> LevelBreakingContext:
        """What every LevelBreaker of this conversion is given."""
        return LevelBreakingContext(
            break_level_callback=self.break_level,
            break_paragraphs_callback=self.break_any_level_chapter_into_paragraphs,
            level_page_rule=self._level_page_rule(),
            name_rule=self._name_rule(),
            diagnostics=self._diagnostics,
            table_registry=self._table_registry,
            font_block_marker=self._font_block_marker,
        )

    def break_any_level_chapter_into_paragraphs(
        self, chapter, contents: list[ContentWithLayout] | None = None
    ) -> None:
        """The chapter argument can be of any level e.g. a TopLevelChapter that holds sub-chapters or a MesoChapter of the last level..."""
        breaker = LevelBreaker(
            level=chapter,
            level_splitter=self.structural_info.lowest_level_to_paragraph_splitter(),
            sublevel_factory=Paragraph,
            sublevel_kind=Paragraph,
            context=self._level_breaking_context(),
        )
        breaker.break_into_sublevels(contents)

    def break_chapter(
        self, chapter: TopLevelChapter | MesoChapter
    ) -> TextWithLayout | None:
        """Break a chapter into the level that follows it in the hierarchy of the
        book (see StructuralInfoBase.level_names): into paragraphs when it is the
        last level, into meso chapters otherwise.

        Answers the name of a sublevel that ends the text of the chapter and
        that has no text yet (see LevelBreaker.break_into_sublevels), None when
        there is none."""
        return self.continue_chapter(chapter, None)

    def continue_chapter(
        self,
        chapter: TopLevelChapter | MesoChapter,
        contents: list[ContentWithLayout] | None,
    ) -> TextWithLayout | None:
        """Break the given texts (the text of the chapter when None) into the
        sublevels of the chapter, as break_chapter does. The texts that a chapter
        was broken with once (the text of its first page) are followed by the
        texts of its next pages, that go on in the chapter and in its last
        sublevels, see LevelBreaker._handle_unbreakable_text."""
        if chapter.depth == len(self.structural_info.level_names):
            self.break_any_level_chapter_into_paragraphs(chapter, contents)
            return None
        return self.break_chapter_into_meso_chapters(chapter, contents)

    def break_chapter_into_meso_chapters(
        self,
        chapter: TopLevelChapter | MesoChapter,
        contents: list[ContentWithLayout] | None = None,
    ) -> TextWithLayout | None:
        sublevel_depth = chapter.depth + 1
        sublevel_label = self.structural_info.level_names[chapter.depth]

        def meso_chapter_factory(layout: PageLayout) -> MesoChapter:
            meso_chapter = MesoChapter("", depth=sublevel_depth, label=sublevel_label)
            meso_chapter.page_layout = layout
            return meso_chapter

        breaker = LevelBreaker(
            level=chapter,
            level_splitter=self.structural_info.level_splitter(chapter.depth),
            sublevel_factory=meso_chapter_factory,
            sublevel_kind=MesoChapter,
            context=self._level_breaking_context(),
            continue_callback=self.continue_chapter,
            # Only the top level chapter is broken with all its pages: the text
            # of any other chapter goes on in the pages that follow
            carries_trailing_name_out=chapter.depth > 1,
        )
        carried_name = breaker.break_into_sublevels(contents)
        return carried_name

    def break_level(self, level: DocumentHierarchicalLevel) -> TextWithLayout | None:
        LEVEL_HANDLERS = {
            Paragraph: self.break_paragraph_into_sentences,
            BlockQuoteParagraph: self.break_paragraph_into_sentences,
            CaptionParagraph: self.break_paragraph_into_sentences,
            BoxParagraph: self.break_paragraph_into_sentences,
            Table: self.break_table,
            TopLevelChapter: self.break_chapter,
            MesoChapter: self.break_chapter,
        }
        handler = LEVEL_HANDLERS.get(type(level))
        if handler:
            return handler(level)
        raise ConverterError(f"Level of type {type(level)} has no break handler.")
