from dataclasses import replace

from .Flow import Block, Flow
from .FlowSentence import FlowSentence
from .HeadingBlock import HeadingBlock
from .Model import (
    BlockQuoteParagraph,
    CaptionParagraph,
    Paragraph,
    TopLevelChapter,
)
from .ParagraphBlock import ParagraphBlock, ParagraphKind
from .DiagnosticsReporter import DiagnosticsReporter
from .Errors import ConverterError
from .GeometryDeclaration import GeometryDeclaration
from .ImplicitListAnnotator import ImplicitListAnnotator
from .Model import Sentence
from .PageBreakSeen import PageBreakSeen
from .PageFirstLineIndentation import (
    PageFirstLineIndentation,
    PageFirstLineIndentationKind,
)
from .PageGeometryRegistry import PageGeometryRegistry
from .FirstLineIndentationReader import FirstLineIndentationReader
from .typo_rules import (
    FootnoteReferenceIsSetInASmallerSize,
    IndentedTailStartsParagraph,
    NumberedItemStartingAPageIsNotAContinuation,
    TypoRuleForMerge,
    TypoRuleVerdict,
)


class ParagraphMerger:
    """Handles merging of paragraphs that span across page boundaries.

    Blockquotes (e.g. the pull quotes of a book page) are ignored when looking
    for "the first/last paragraph of a page". A blockquote is a floating box
    placed on the page: it is not part of the running text that flows from the
    bottom of a page to the top of the next one. When a blockquote happens to
    be the last (resp. first) element of a page, selecting it would break the
    reconstitution of a paragraph that spreads over two pages:
    - as the last element of its page: the blockquote (that usually ends with a
      complete sentence) would be taken for the end of the page, no merge would
      be attempted, and the paragraph cut by the page break would stay in two
      pieces;
    - as the first element of its page: the blockquote would be merged as if it
      was the continuation of the unfinished sentence of the previous page.
    Skipping blockquotes on both sides keeps the text flow intact.
    """

    def __init__(
        self,
        structural_info,
        diagnostics: DiagnosticsReporter | None = None,
        page_geometries: PageGeometryRegistry | None = None,
    ) -> None:
        self.structural_info = structural_info
        self._page_geometries = (
            page_geometries if page_geometries is not None else PageGeometryRegistry()
        )
        self._first_line_indentation_reader = FirstLineIndentationReader(
            self._page_geometries, structural_info
        )
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        # The lists of the book (see ImplicitListAnnotator)
        self._implicit_lists = ImplicitListAnnotator(
            structural_info.implicit_list_declarations, self._page_geometries
        )
        for declaration in structural_info.implicit_list_declarations:
            for style_name in getattr(declaration, "item_start_styles", ()):
                if not structural_info.geometry_declares_style(style_name):
                    # ImplicitListFontBasedDeclaration (its trap), see
                    # docs/implicit_lists.md
                    self._diagnostics.warn(
                        f"{declaration.warning_message}: the lead words of the "
                        f"items are set in the style {style_name!r}, which the "
                        f"geometry of the book does not declare: no item is found."
                    )
        # The rules come from the rule register of the structural information
        self._chapter_rule = structural_info.rule_register.get(
            "MergeNeverCrossesAChapterOrSubChapter"
        )
        self._text_flow_rule = structural_info.rule_register.get(
            "TableBetweenInterruptsTheTextFlow"
        )
        self._footnote_rule = structural_info.rule_if_holds(
            FootnoteReferenceIsSetInASmallerSize.name
        )
        if self._footnote_rule is not None and not (
            structural_info.geometry_declares_style(
                GeometryDeclaration.FOOTNOTE_REFERENCE
            )
        ):
            # Rule FootnoteReferenceIsSetInASmallerSize (its trap), see
            # docs/rules_configurable.md
            self._diagnostics.warn(
                "The rule FootnoteReferenceIsSetInASmallerSize holds but the "
                "structural information declares no footnote reference style (the "
                f"style {GeometryDeclaration.FOOTNOTE_REFERENCE!r} of its "
                "geometry): it finds no footnote reference."
            )
        self._indented_tail_rule = structural_info.rule_if_holds(
            IndentedTailStartsParagraph.name
        )
        if (
            self._indented_tail_rule is not None
            and not structural_info.geometry_declares_first_line_indent()
        ):
            # Rule IndentedTailStartsParagraph (its trap), see
            # docs/rules_configurable.md
            self._diagnostics.warn(
                "The rule IndentedTailStartsParagraph holds but the structural "
                "information declares no first line indent (first_line_indent_in_"
                "points of its geometry): it finds no indented first line."
            )
        self._merge_rules: list[TypoRuleForMerge] = (
            structural_info.rule_register.merge_rules()
        )
        # The page breaks of running text that the typographic rules were asked
        # about (whatever the document declares): what a rule is evaluated on
        self.page_breaks_seen: list[PageBreakSeen] = []

    def _without_footnote_reference(
        self, head: Sentence | FlowSentence, page_number: int
    ) -> Sentence | FlowSentence:
        """The last sentence of a page, less the footnote reference that ends the
        page (rule FootnoteReferenceIsSetInASmallerSize, see
        docs/rules_configurable.md). The reference stays in the sentence of the
        document: this is the copy that the rules are asked about."""
        if self._footnote_rule is None:
            return head
        geometry = self._page_geometries.get_geometry(page_number)
        if geometry is None:
            return head
        text = self._footnote_rule.without_the_reference(head.text, geometry.spans)
        return FlowSentence(text, head.page_layout)

    def _first_line_indentation_of_the_tail_page(
        self, tail: Sentence
    ) -> PageFirstLineIndentation:
        """The indentation of the first printed line of the page that the tail
        starts (rule IndentedTailStartsParagraph, see docs/rules_configurable.md).
        A page whose lines cannot be read is reported for a document that holds
        the rule (its trap)."""
        indentation = self._first_line_indentation_reader.first_line_indentation(
            tail.page_layout.page_number, tail.text
        )
        if (
            self._indented_tail_rule is not None
            and indentation.kind is PageFirstLineIndentationKind.UNKNOWN
        ):
            self._diagnostics.debug(
                f"The first line of page {tail.page_layout.page_number} "
                f"(starts with: {tail.text[:60]!r}) was not found or has no line "
                f"below it: its indentation is unknown."
            )
        return indentation

    def _continues(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> bool:
        """Whether the tail (the first sentence of a page) continues the head (the
        last sentence of the page before), according to the typographic rules the
        structural info declares to hold.

        The page_first_line_indentation (the indentation of the first printed line
        of the page of the tail) is given for the paragraph merge only: captions
        and blockquotes are indented by nature.

        The rules are asked in order, the first verdict that is not NO_OPINION
        decides. When no declared rule decides the answer is no: a false split
        leaves a paragraph in two pieces, a false merge glues a sentence onto
        another page (a design preference, not a rule). The declared rules are also
        asked whether the page break contradicts them (a warning, see
        TypoRuleForMerge.contradicted_by).
        """
        holding_rules = [
            rule
            for rule in self._merge_rules
            if self.structural_info.rule_holds(rule.name)
        ]
        for rule in holding_rules:
            if rule.contradicted_by(head, tail, page_first_line_indentation):
                self._diagnostics.warn(
                    f"The rule {rule.name} is declared to hold but the page break "
                    f"between page {head.page_layout.page_number} "
                    f"(ends with: {head.text[-60:]!r}) and page "
                    f"{tail.page_layout.page_number} "
                    f"(starts with: {tail.text[:60]!r}) contradicts it."
                )
        for rule in holding_rules:
            verdict = rule.verdict(head, tail, page_first_line_indentation)
            if verdict is not TypoRuleVerdict.NO_OPINION:
                return verdict is TypoRuleVerdict.CONTINUES
        return False

    def _page_requires_paragraph_continuation(self, page_number: int) -> bool:
        # A page that declares nothing requires the continuation (looks a bit
        # ambitious but let's try it)
        return not self.structural_info.page_info(page_number).paragraph_fits_on_page

    def _page_requires_blockquote_continuation(self, page_number: int) -> bool:
        return not self.structural_info.page_info(page_number).blockquote_fits_on_page

    def _page_breaks_to_mend(self, top_level_chapter, page_requires_continuation):
        """The page breaks of a top level chapter that may have cut an element
        in two, in order, as (page number, number of the page that continues it).

        A page that does not require a continuation (it is flagged as such by
        the structural info) opens no page break, and neither does a page
        followed by a new chapter. The pages that the structural info skips are
        left aside: the page that continues is the first one not skipped.
        """
        if not isinstance(top_level_chapter, TopLevelChapter):
            return
        yield from self._page_breaks_between(
            top_level_chapter.pages, page_requires_continuation
        )

    def _page_breaks_between(self, pages, page_requires_continuation):
        """The page breaks to mend (see _page_breaks_to_mend) of the pages of a
        top level chapter."""
        for page_index in range(0, len(pages) - 1):
            page_number = pages[page_index].page_number
            if not page_requires_continuation(page_number):
                continue
            next_page_number = (
                self.structural_info.get_page_number_finishing_last_paragraph(
                    page_number
                )
            )
            # Rule MergeNeverCrossesAChapterOrSubChapter, see
            # docs/rules_implicit.md
            if self._chapter_rule.page_break_crosses_a_chapter(
                self.structural_info.holds_new_chapter(next_page_number)
            ):
                continue
            yield page_number, next_page_number

    @staticmethod
    def _paragraphs_of_page(
        top_level_chapter,
        page_number: int,
        blockquotes_included: bool,
        captions_included: bool = False,
    ) -> list[Paragraph]:
        """The paragraphs lying on a page, in reading order. The blockquotes and
        the captions are no part of the text flow (see class documentation, and
        the rule CaptionIsSetInACaptionFont) unless asked for."""
        return [
            leaf
            for leaf in top_level_chapter.leaves_in_reading_order()
            if isinstance(leaf, Paragraph)
            # Rule CaptionIsSetInACaptionFont, see docs/rules_configurable.md
            and (captions_included or not isinstance(leaf, CaptionParagraph))
            and (blockquotes_included or not isinstance(leaf, BlockQuoteParagraph))
            and leaf.has_page_number(page_number)
        ]

    def _first_paragraph_of_page(
        self,
        top_level_chapter,
        page_number: int,
        blockquotes_included: bool = False,
        captions_included: bool = False,
    ) -> Paragraph | None:
        paragraphs = self._paragraphs_of_page(
            top_level_chapter, page_number, blockquotes_included, captions_included
        )
        return paragraphs[0] if paragraphs else None

    def _last_paragraph_of_page(
        self,
        top_level_chapter,
        page_number: int,
        blockquotes_included: bool = False,
        captions_included: bool = False,
    ) -> Paragraph | None:
        paragraphs = self._paragraphs_of_page(
            top_level_chapter, page_number, blockquotes_included, captions_included
        )
        return paragraphs[-1] if paragraphs else None

    def reconstitute_paragraphs_spreading_over_two_pages(
        self, top_level_chapter
    ) -> None:
        """Merge paragraphs that were split across page boundaries.

        When a page ends with an unfinished Paragraph then the next page begins
        with the end of that Paragraph. In order to reconstitute such Paragraphs
        that were split in two, we need to:
        - find the last Paragraph of a page that is not annotated with the
          "paragraph_fits_on_page" flag
        - the next Paragraph holds the end of the original paragraph
        - merge those two paragraphs into a single Paragraph
        - when doing so make sure that the sentence that got split gets also
          properly reconstituted
        """
        for page_number, next_page_number in self._page_breaks_to_mend(
            top_level_chapter, self._page_requires_paragraph_continuation
        ):
            ill_starting_paragraph = self._first_paragraph_of_page(
                top_level_chapter, next_page_number
            )
            if ill_starting_paragraph is None:
                # Only the search over the whole top level chapter failing is
                # anomalous: sub chapters not holding the page is expected.
                self._diagnostics.warn(
                    f"No paragraph with page number {next_page_number} found "
                    f"(needed to continue the paragraph of page {page_number})."
                )
                continue

            ill_ending_paragraph = self._last_paragraph_of_page(
                top_level_chapter, page_number
            )
            if ill_ending_paragraph is None:
                continue
            if not ill_ending_paragraph.get_sentences():
                continue
            # Rule BoxIsATitledBlockInACaptionFont, see docs/rules_configurable.md
            # A box starting a page does not continue the running text above it,
            # nor does the running text starting a page continue a box.
            if type(ill_ending_paragraph) is not type(ill_starting_paragraph):
                continue
            # Rule TableBetweenInterruptsTheTextFlow, see
            # docs/rules_implicit.md
            # A table between the two paragraphs interrupts the text flow
            # (e.g. a sentence announcing the table "... align:" is not
            # continued by the paragraph commenting the table).
            if self._text_flow_rule.lies_between(
                top_level_chapter, ill_ending_paragraph, ill_starting_paragraph
            ):
                continue
            # A tail that does not continue the head means there is nothing to
            # continue: not merging is then correct, whatever the hierarchical
            # parents are.
            if not ill_starting_paragraph.get_sentences():
                continue
            head = self._without_footnote_reference(
                ill_ending_paragraph.get_sentences()[-1], page_number
            )
            tail = ill_starting_paragraph.get_sentences()[0]
            # Rule IndentedTailStartsParagraph, see docs/rules_configurable.md
            page_first_line_indentation = self._first_line_indentation_of_the_tail_page(
                tail
            )
            self.page_breaks_seen.append(
                PageBreakSeen.of(head, tail, page_first_line_indentation)
            )
            if not self._continues(head, tail, page_first_line_indentation):
                continue
            if self._a_list_separates(ill_ending_paragraph, ill_starting_paragraph):
                continue

            self._merge_across_page_break(
                ill_ending_paragraph,
                ill_starting_paragraph,
                page_number,
                next_page_number,
            )

    def _a_list_separates(
        self, ill_ending_paragraph: Paragraph, ill_starting_paragraph: Paragraph
    ) -> bool:
        """Whether the paragraph that starts a page belongs to a list, or follows
        the last item of one, so that it is no continuation of the paragraph that
        ends the page before."""
        # The item of a numbered list (e.g. an endnote) starting a page
        # is not the end of the paragraph above, even when the sentence
        # of that paragraph is not recognized as complete (e.g. because
        # it ends with a closing quotation mark).
        if self._heuristic_starts_next_numbered_list_item(
            ill_ending_paragraph, ill_starting_paragraph
        ):
            return True
        # The item of a list (it starts with a marker of the book, or it
        # belongs to a list that the book declares) starting a page is not
        # the end of the paragraph above, e.g. the last item of the list
        # above when it bears no final punctuation.
        if self._implicit_lists.starts_an_item(
            ill_starting_paragraph.get_markdown_text(),
            ill_starting_paragraph.page_layout.page_number,
        ):
            return True
        # Likewise, what starts the page that follows the last item of a
        # list is no continuation of that item.
        if (
            self._implicit_lists.ends_a_list(
                ill_ending_paragraph.get_markdown_text(),
                ill_ending_paragraph.page_layout.page_number,
            )
            and not ill_starting_paragraph.get_markdown_text()[:1].islower()
        ):
            return True
        return False

    def _heuristic_starts_next_numbered_list_item(
        self, ill_ending_paragraph: Paragraph, ill_starting_paragraph: Paragraph
    ) -> bool:
        """Whether the paragraph starting a page is the next item of a numbered list.

        Heuristic, see NumberedListAnnotator. Assumption: a paragraph that
        begins with the number following the last item above is an item, not
        the end of the paragraph cut by the page break. Failure mode: a
        paragraph really cut right before such a number is left unmerged.
        Disable: a document that does not hold the rule
        NumberedItemStartingAPageIsNotAContinuation.
        """
        # Rule NumberedItemStartingAPageIsNotAContinuation, see
        # docs/rules_configurable.md
        numbered_item_rule = self.structural_info.rule_if_holds(
            NumberedItemStartingAPageIsNotAContinuation.name
        )
        if numbered_item_rule is None:
            return False
        owner = ill_ending_paragraph._owning_hierarchical_level
        sibling_texts = []
        for sibling in owner.get_sublevels():
            if isinstance(sibling, Paragraph):
                sibling_texts.append(sibling.get_markdown_text())
            if sibling is ill_ending_paragraph:
                break
        return numbered_item_rule.starts_next_item(
            sibling_texts, ill_starting_paragraph.get_markdown_text()
        )

    def _merge_across_page_break(
        self,
        ill_ending_paragraph: Paragraph,
        ill_starting_paragraph: Paragraph,
        page_number: int,
        next_page_number: int,
        cut_inside_a_sentence: bool = True,
    ) -> None:
        """Merge the two halves (paragraphs or blockquotes) of an element that
        was cut by a page break, unless they do not share the same parent. When
        the cut is not inside a sentence (a bullet item that starts the page) the
        sentences stay apart, each on its own page."""
        # Assert that the page_layout of the two paragraphs do differ
        if ill_ending_paragraph.page_layout == ill_starting_paragraph.page_layout:
            raise ConverterError(
                f"Error: the page layout of the two paragraphs to be merged is the same. This is not expected.\nParagraph ending on page number {page_number} has page layout {repr(ill_ending_paragraph.page_layout)}\nParagraph starting on page number {next_page_number} has page layout {repr(ill_starting_paragraph.page_layout)}"
            )

        last_sentence_of_ill_ending_paragraph = ill_ending_paragraph.get_sentences()[-1]

        # Rule MergeNeverCrossesAChapterOrSubChapter (its trap), see
        # docs/rules_implicit.md
        boundary = self._chapter_rule.boundary_between(
            ill_ending_paragraph, ill_starting_paragraph
        )
        if boundary is not None:
            self._diagnostics.warn(
                f"The rule {self._chapter_rule.name} forbids merging the paragraph "
                f"ending page {ill_ending_paragraph.page_layout.page_number} "
                f"(ends with: {last_sentence_of_ill_ending_paragraph.text[-60:]!r}) "
                f"and the paragraph starting page "
                f"{ill_starting_paragraph.page_layout.page_number} "
                f"(starts with: {ill_starting_paragraph.get_sentences()[0].text[:60]!r}), "
                f"because {boundary}"
            )
            return

        # Proceed with the merging
        first_sentence_of_ill_starting_paragraph = (
            ill_starting_paragraph.get_sentences()[0]
        )
        if cut_inside_a_sentence:
            # First merge the two sentences:
            last_sentence_of_ill_ending_paragraph.append(
                first_sentence_of_ill_starting_paragraph
            )
            ill_starting_paragraph.remove_sentence(
                first_sentence_of_ill_starting_paragraph
            )
        # Then merge the two paragraphs:
        ill_ending_paragraph.merge(ill_starting_paragraph)

    def reconstitute_captions_spreading_over_two_pages(self, top_level_chapter) -> None:
        """Merge the captions that were cut by a page break.

        A caption is never merged with the running text (rule
        CaptionIsSetInACaptionFont), but a caption can itself spread over two
        pages: a caption ending a page on an unfinished sentence, immediately
        followed by a caption starting the next page, is the two halves of a
        single caption. The pages flagged with "paragraph_fits_on_page" are left
        untouched.
        """
        for page_number, next_page_number in self._page_breaks_to_mend(
            top_level_chapter, self._page_requires_paragraph_continuation
        ):
            # Blockquotes and captions included: what ends and starts the pages,
            # whatever its kind, must be captions.
            ending_element = self._last_paragraph_of_page(
                top_level_chapter,
                page_number,
                blockquotes_included=True,
                captions_included=True,
            )
            if not isinstance(ending_element, CaptionParagraph):
                continue
            starting_element = self._first_paragraph_of_page(
                top_level_chapter,
                next_page_number,
                blockquotes_included=True,
                captions_included=True,
            )
            if not isinstance(starting_element, CaptionParagraph):
                continue
            if (
                not ending_element.get_sentences()
                or not starting_element.get_sentences()
            ):
                continue
            # A tail that does not continue the head means two distinct captions,
            # unless it is an item of the list of bullets that the caption holds.
            starts_with_a_bullet = starting_element.get_sentences()[0].text.startswith(
                "\u2022"
            )
            if not starts_with_a_bullet and not self._continues(
                self._without_footnote_reference(
                    ending_element.get_sentences()[-1], page_number
                ),
                starting_element.get_sentences()[0],
            ):
                continue
            self._merge_across_page_break(
                ending_element,
                starting_element,
                page_number,
                next_page_number,
                cut_inside_a_sentence=not starts_with_a_bullet,
            )

    def reconstitute_blockquotes_spreading_over_two_pages(
        self, top_level_chapter
    ) -> None:
        """Merge the blockquotes (pull quotes) that were cut by a page break.

        A blockquote ending a page on an unfinished sentence, immediately
        followed (the pages skipped by the structural info left aside) by a
        blockquote starting the next page, is the two halves of a single
        blockquote. A paragraph starting the next page is running text and is
        never glued to a blockquote. The pages flagged with
        "blockquote_fits_on_page" are left untouched.
        """
        for page_number, next_page_number in self._page_breaks_to_mend(
            top_level_chapter, self._page_requires_blockquote_continuation
        ):
            # Blockquotes included: what ends and starts the pages, whatever
            # its kind, must be blockquotes.
            ending_element = self._last_paragraph_of_page(
                top_level_chapter, page_number, blockquotes_included=True
            )
            if not isinstance(ending_element, BlockQuoteParagraph):
                continue
            starting_element = self._first_paragraph_of_page(
                top_level_chapter, next_page_number, blockquotes_included=True
            )
            if not isinstance(starting_element, BlockQuoteParagraph):
                continue
            if (
                not ending_element.get_sentences()
                or not starting_element.get_sentences()
            ):
                continue
            # A tail that does not continue the head means two distinct
            # blockquotes.
            if not self._continues(
                self._without_footnote_reference(
                    ending_element.get_sentences()[-1], page_number
                ),
                starting_element.get_sentences()[0],
            ):
                continue
            self._merge_across_page_break(
                ending_element, starting_element, page_number, next_page_number
            )

    # What follows is the same work on the flow of blocks (see Flow, and
    # docs/design_flow.md): the flow given is left as it is, the flow that comes
    # back holds the merged blocks.

    def merge_blockquotes(self, flow: Flow) -> Flow:
        """The flow in which the blockquotes that were cut by a page break are
        whole (see reconstitute_blockquotes_spreading_over_two_pages). The block
        that is merged into the one before it is gone with its id: a record
        anchored to it is left as it is."""
        return self._merged_over_page_breaks(
            flow,
            self._page_requires_blockquote_continuation,
            self._merge_blockquote_over_page_break,
        )

    def _merged_over_page_breaks(self, flow: Flow, page_requires_continuation, merge):
        """The flow, once the page breaks to mend of each top level chapter, in
        reading order, were given to the merge (a method that takes the blocks, the
        index of the heading of the chapter, and the two page numbers, and changes
        the blocks)."""
        blocks = list(flow.blocks)
        index = 0
        while index < len(blocks):
            heading = blocks[index]
            if isinstance(heading, HeadingBlock) and heading.depth == 1:
                for page_number, next_page_number in self._page_breaks_between(
                    heading.pages, page_requires_continuation
                ):
                    merge(blocks, index, page_number, next_page_number)
            index += 1
        return Flow(tuple(blocks), flow.page_records)

    @staticmethod
    def _indexes_of_page(
        blocks: list[Block],
        heading_index: int,
        page_number: int,
        blockquotes_included: bool,
        captions_included: bool = False,
    ) -> list[int]:
        """The indexes of the paragraphs lying on a page in the top level chapter
        that the heading opens, in reading order (see _paragraphs_of_page)."""
        indexes = []
        for index in range(heading_index + 1, len(blocks)):
            block = blocks[index]
            if isinstance(block, HeadingBlock) and block.depth == 1:
                break
            if (
                isinstance(block, ParagraphBlock)
                # Rule CaptionIsSetInACaptionFont, see docs/rules_configurable.md
                and (captions_included or block.kind is not ParagraphKind.CAPTION)
                and (blockquotes_included or block.kind is not ParagraphKind.BLOCKQUOTE)
                and block.page_layout.page_number == page_number
            ):
                indexes.append(index)
        return indexes

    def _merge_blockquote_over_page_break(
        self,
        blocks: list[Block],
        heading_index: int,
        page_number: int,
        next_page_number: int,
    ) -> None:
        # Blockquotes included: what ends and starts the pages, whatever its kind,
        # must be blockquotes.
        ending = self._indexes_of_page(blocks, heading_index, page_number, True)
        starting = self._indexes_of_page(blocks, heading_index, next_page_number, True)
        if not ending or not starting:
            return
        ending_block, starting_block = blocks[ending[-1]], blocks[starting[0]]
        if (
            ending_block.kind is not ParagraphKind.BLOCKQUOTE
            or starting_block.kind is not ParagraphKind.BLOCKQUOTE
        ):
            return
        if not ending_block.sentences or not starting_block.sentences:
            return
        # A tail that does not continue the head means two distinct blockquotes.
        if not self._continues(
            self._without_footnote_reference(ending_block.sentences[-1], page_number),
            starting_block.sentences[0],
        ):
            return
        self._merge_blocks_across_page_break(
            blocks, ending[-1], starting[0], page_number, next_page_number
        )

    def _merge_blocks_across_page_break(
        self,
        blocks: list[Block],
        ending_index: int,
        starting_index: int,
        page_number: int,
        next_page_number: int,
        cut_inside_a_sentence: bool = True,
    ) -> None:
        """Merge the two halves (paragraphs or blockquotes) of an element that was
        cut by a page break, unless they do not share the same holder (see
        _merge_across_page_break). The starting block goes, the ending block
        keeps its id."""
        ending, starting = blocks[ending_index], blocks[starting_index]
        # Assert that the page_layout of the two paragraphs do differ
        if ending.page_layout == starting.page_layout:
            raise ConverterError(
                f"Error: the page layout of the two paragraphs to be merged is the same. This is not expected.\nParagraph ending on page number {page_number} has page layout {repr(ending.page_layout)}\nParagraph starting on page number {next_page_number} has page layout {repr(starting.page_layout)}"
            )
        holders = Flow(tuple(blocks)).holder_indexes()
        # Rule MergeNeverCrossesAChapterOrSubChapter (its trap), see
        # docs/rules_implicit.md
        boundary = self._chapter_rule.boundary_between_holders(
            None if holders[ending_index] is None else blocks[holders[ending_index]],
            (
                None
                if holders[starting_index] is None
                else blocks[holders[starting_index]]
            ),
        )
        if boundary is not None:
            self._diagnostics.warn(
                f"The rule {self._chapter_rule.name} forbids merging the paragraph "
                f"ending page {ending.page_layout.page_number} "
                f"(ends with: {ending.sentences[-1].text[-60:]!r}) "
                f"and the paragraph starting page "
                f"{starting.page_layout.page_number} "
                f"(starts with: {starting.sentences[0].text[:60]!r}), "
                f"because {boundary}"
            )
            return
        if cut_inside_a_sentence:
            sentences = (
                ending.sentences[:-1]
                + (ending.sentences[-1].followed_by(starting.sentences[0]),)
                + starting.sentences[1:]
            )
        else:
            sentences = ending.sentences + starting.sentences
        blocks[ending_index] = replace(ending, sentences=sentences)
        del blocks[starting_index]

    def merge_captions(self, flow: Flow) -> Flow:
        """The flow in which the captions that were cut by a page break are whole
        (see reconstitute_captions_spreading_over_two_pages)."""
        return self._merged_over_page_breaks(
            flow,
            self._page_requires_paragraph_continuation,
            self._merge_caption_over_page_break,
        )

    def _merge_caption_over_page_break(
        self,
        blocks: list[Block],
        heading_index: int,
        page_number: int,
        next_page_number: int,
    ) -> None:
        # Blockquotes and captions included: what ends and starts the pages,
        # whatever its kind, must be captions.
        ending = self._indexes_of_page(blocks, heading_index, page_number, True, True)
        starting = self._indexes_of_page(
            blocks, heading_index, next_page_number, True, True
        )
        if not ending or not starting:
            return
        ending_block, starting_block = blocks[ending[-1]], blocks[starting[0]]
        if (
            ending_block.kind is not ParagraphKind.CAPTION
            or starting_block.kind is not ParagraphKind.CAPTION
        ):
            return
        if not ending_block.sentences or not starting_block.sentences:
            return
        # A tail that does not continue the head means two distinct captions,
        # unless it is an item of the list of bullets that the caption holds.
        starts_with_a_bullet = starting_block.sentences[0].text.startswith("•")
        if not starts_with_a_bullet and not self._continues(
            self._without_footnote_reference(ending_block.sentences[-1], page_number),
            starting_block.sentences[0],
        ):
            return
        self._merge_blocks_across_page_break(
            blocks,
            ending[-1],
            starting[0],
            page_number,
            next_page_number,
            cut_inside_a_sentence=not starts_with_a_bullet,
        )

    def merge_paragraphs(self, flow: Flow) -> Flow:
        """The flow in which the paragraphs that were cut by a page break are
        whole (see reconstitute_paragraphs_spreading_over_two_pages). The page
        breaks that the rules were asked about are added to page_breaks_seen."""
        return self._merged_over_page_breaks(
            flow,
            self._page_requires_paragraph_continuation,
            self._merge_paragraph_over_page_break,
        )

    def _merge_paragraph_over_page_break(
        self,
        blocks: list[Block],
        heading_index: int,
        page_number: int,
        next_page_number: int,
    ) -> None:
        starting = self._indexes_of_page(blocks, heading_index, next_page_number, False)
        if not starting:
            # Only the search over the whole top level chapter failing is
            # anomalous: sub chapters not holding the page is expected.
            self._diagnostics.warn(
                f"No paragraph with page number {next_page_number} found "
                f"(needed to continue the paragraph of page {page_number})."
            )
            return
        ending = self._indexes_of_page(blocks, heading_index, page_number, False)
        if not ending:
            return
        ending_index, starting_index = ending[-1], starting[0]
        ending_block, starting_block = blocks[ending_index], blocks[starting_index]
        if not ending_block.sentences:
            return
        # Rule BoxIsATitledBlockInACaptionFont, see docs/rules_configurable.md
        # A box starting a page does not continue the running text above it,
        # nor does the running text starting a page continue a box.
        if ending_block.kind is not starting_block.kind:
            return
        # Rule TableBetweenInterruptsTheTextFlow, see docs/rules_implicit.md
        chapter_end = heading_index + 1
        while chapter_end < len(blocks) and not (
            isinstance(blocks[chapter_end], HeadingBlock)
            and blocks[chapter_end].depth == 1
        ):
            chapter_end += 1
        if self._text_flow_rule.lies_between_blocks(
            blocks[heading_index + 1 : chapter_end], ending_block, starting_block
        ):
            return
        # A tail that does not continue the head means there is nothing to
        # continue: not merging is then correct, whatever the holders are.
        if not starting_block.sentences:
            return
        head = self._without_footnote_reference(ending_block.sentences[-1], page_number)
        tail = starting_block.sentences[0]
        # Rule IndentedTailStartsParagraph, see docs/rules_configurable.md
        page_first_line_indentation = self._first_line_indentation_of_the_tail_page(
            tail
        )
        self.page_breaks_seen.append(
            PageBreakSeen.of(head, tail, page_first_line_indentation)
        )
        if not self._continues(head, tail, page_first_line_indentation):
            return
        if self._a_list_separates_blocks(blocks, ending_index, starting_index):
            return
        self._merge_blocks_across_page_break(
            blocks, ending_index, starting_index, page_number, next_page_number
        )

    def _a_list_separates_blocks(
        self, blocks: list[Block], ending_index: int, starting_index: int
    ) -> bool:
        """As _a_list_separates, for two blocks."""
        ending, starting = blocks[ending_index], blocks[starting_index]
        if self._heuristic_starts_next_numbered_list_item_of_blocks(
            blocks, ending_index, starting
        ):
            return True
        if self._implicit_lists.starts_an_item(
            starting.markdown_text, starting.page_layout.page_number
        ):
            return True
        if (
            self._implicit_lists.ends_a_list(
                ending.markdown_text, ending.page_layout.page_number
            )
            and not starting.markdown_text[:1].islower()
        ):
            return True
        return False

    def _heuristic_starts_next_numbered_list_item_of_blocks(
        self, blocks: list[Block], ending_index: int, starting: ParagraphBlock
    ) -> bool:
        """As _heuristic_starts_next_numbered_list_item: the paragraphs that the
        holder of the ending paragraph holds, up to it, are the list above."""
        # Rule NumberedItemStartingAPageIsNotAContinuation, see
        # docs/rules_configurable.md
        numbered_item_rule = self.structural_info.rule_if_holds(
            NumberedItemStartingAPageIsNotAContinuation.name
        )
        if numbered_item_rule is None:
            return False
        holders = Flow(tuple(blocks)).holder_indexes()
        sibling_texts = [
            blocks[index].markdown_text
            for index in range(ending_index + 1)
            if holders[index] == holders[ending_index]
            and isinstance(blocks[index], ParagraphBlock)
        ]
        return numbered_item_rule.starts_next_item(
            sibling_texts, starting.markdown_text
        )
