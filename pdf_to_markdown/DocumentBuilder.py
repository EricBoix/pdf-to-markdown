from .Model import DocumentHierarchicalRoot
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
from .ChapterPages import ChapterPages
from .DocumentBreaker import DocumentBreaker
from .Errors import ConverterError
from .ParagraphMerger import ParagraphMerger
from .ImplicitListAnnotator import ImplicitListAnnotator
from .ImplicitListItemArranger import ImplicitListItemArranger
from .ListAnnotationPass import ListAnnotationPass
from .BlockquoteDeduplicator import BlockquoteDeduplicator
from .PagePlacer import PagePlacer
from .PageBreakSeen import PageBreakSeen
from .BlockMaker import BlockMaker
from .DocumentBlockBreaker import DocumentBlockBreaker
from .SectionDropper import SectionDropper
from .TreeBuilder import TreeBuilder
from .FontBlockMarker import FontBlockMarker
from .TableRegistry import TableRegistry
from .typo_rules import (
    BlockquoteRepeatingParagraphIsDropped,
    ReadingOrderIsLineOrder,
    IllustrationRepeatingBodyIsDropped,
)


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
        # The page breaks that the typographic rules were asked about (whatever the
        # document declares), known once the document is built: what a rule is
        # evaluated on
        self._page_breaks_seen: tuple[PageBreakSeen, ...] = ()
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
        return list(self._page_breaks_seen)

    def build_document(self) -> None:
        """Build the Document object out of converter extracted chapters."""
        chapters = self.break_document_into_chapters()
        # The levels are broken into the blocks of a flow (see Flow): no tree
        # stands before the end.
        flow = DocumentBlockBreaker(
            self.structural_info,
            self._block_maker,
            self._table_registry,
            self._font_block_marker,
            diagnostics=self._diagnostics,
        ).break_chapters(chapters)
        self._font_block_marker.report_runs_never_read()
        # The passes that reshape the document work on one flow of blocks (see
        # Flow, and docs/design_flow.md): the document is read once, each pass
        # gives the flow that the next one takes, and the tree is built once
        # from what is left. The records that the passes make (the sections and
        # the blockquotes dropped) are anchored to the ids of the blocks, and come
        # back anchored to the elements that are built.
        # Dropping the sections first prevents a paragraph from being glued to
        # the text of a dropped section.
        flow = self._section_dropper.drop(flow)
        section_record_count = len(flow.page_records)
        # The blockquotes first: when a paragraph is merged the blockquotes
        # between its halves are moved, they must then be whole.
        flow = self._paragraph_merger.merge_blockquotes(flow).flow
        flow = self._paragraph_merger.merge_captions(flow).flow
        paragraphs_merged = self._paragraph_merger.merge_paragraphs(flow)
        flow = paragraphs_merged.flow
        self._page_breaks_seen = paragraphs_merged.page_breaks_seen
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
        # The records of the sections dropped (the markdown tells where), and of
        # the blockquotes dropped
        section_records = records[:section_record_count]
        blockquote_records = records[section_record_count:]
        # Last, once the order of the text is final: the page breaks stand
        # between what is on different pages.
        self.document.page_plan = self._page_placer.place(
            self.document,
            [
                *self._left_out_page_records(),
                *blockquote_records,
                *section_records,
                *self._page_notes_of_the_pages_kept(),
            ],
        )
        # The document is final: tell each paragraph its place in the lists, for
        # the writing of the markdown.
        ListAnnotationPass(self.settings).annotate(self.document)
        # The document is final, and nothing read a number before: one pass
        # numbers it.
        Numbering.apply(self.document)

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

    def break_document_into_chapters(self) -> list[ChapterPages]:
        """Break the pages of the pdf document into top level chapters (see
        ChapterPages): the document holds none of them before the end of the
        build."""
        document_breaker = DocumentBreaker(
            self.pdf_filename,
            self.structural_info,
            self._table_registry,
            diagnostics=self._diagnostics,
            page_geometries=self._page_geometries,
        )
        chapters = document_breaker.break_document_into_chapters()
        self._dropped_footnote_marks = document_breaker.dropped_footnote_marks
        self._page_notes = document_breaker.page_notes
        return chapters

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
