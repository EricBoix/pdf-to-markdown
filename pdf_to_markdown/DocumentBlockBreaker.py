from typing import Sequence

from .BlockBreaker import BlockBreaker, BlockBreakingContext
from .BlockMaker import BlockMaker
from .BlockSequence import BlockSequence
from .ChapterPages import ChapterPages
from .DiagnosticsReporter import DiagnosticsReporter
from .Flow import Flow
from .FontBlockMarker import FontBlockMarker
from .TableRegistry import TableRegistry
from .TextWithLayout import ContentWithLayout, TextWithLayout


class DocumentBlockBreaker:
    """Breaks the top level chapters of a document into the blocks of a flow, as
    DocumentBuilder breaks them into a tree (break_chapter, continue_chapter,
    break_chapter_into_meso_chapters, break_any_level_chapter_into_paragraphs):
    each level is broken into the level that follows it in the hierarchy of the
    book (see StructuralInfoBase.level_names), into paragraphs when it is the last.
    """

    def __init__(
        self,
        structural_info,
        block_maker: BlockMaker,
        table_registry: TableRegistry,
        font_block_marker: FontBlockMarker,
        diagnostics: DiagnosticsReporter | None = None,
    ) -> None:
        self._structural_info = structural_info
        self._block_maker = block_maker
        self._table_registry = table_registry
        self._font_block_marker = font_block_marker
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        self._sequence = BlockSequence()
        self._context = BlockBreakingContext(
            sequence=self._sequence,
            block_maker=block_maker,
            break_level_callback=self.continue_chapter,
            break_paragraphs_callback=self.break_paragraphs,
            level_page_rule=structural_info.rule_register.get(
                "LevelIsOnItsPrintedPage"
            ),
            name_rule=structural_info.rule_register.get(
                "UppercaseNameSplitAcrossLinesIsOneWord"
            ),
            diagnostics=self._diagnostics,
            table_registry=table_registry,
            font_block_marker=font_block_marker,
        )

    def break_chapters(self, chapters: Sequence[ChapterPages]) -> Flow:
        """The flow of the top level chapters (see ChapterPages: what
        DocumentBreaker found, a name, a label, a layout and the pages that
        constitute them), in order."""
        for chapter in chapters:
            index = self._sequence.open_heading(
                chapter.name,
                1,
                chapter.label,
                chapter.page_layout,
                tuple(chapter.pages),
            )
            self.continue_chapter(index, None)
        return self._sequence.to_flow()

    def continue_chapter(
        self, level: int, contents: list[ContentWithLayout] | None
    ) -> TextWithLayout | None:
        """Break the given texts (the text of the level when None: the pages of a
        top level chapter) into the sublevels of the level. The texts that a level
        was broken with once (the text of its first page) are followed by the
        texts of its next pages, that go on in the level and in its last sublevels
        (see BlockBreaker._handle_unbreakable_text).

        Answers the name of a sublevel that ends the text of the level and that
        has no text yet (see BlockBreaker.break_into_sublevels), None when there
        is none."""
        depth = self._sequence.heading(level).depth
        if depth == len(self._structural_info.level_names):
            self.break_paragraphs(level, contents)
            return None
        return self._break_into_sub_chapters(level, depth, contents)

    def _break_into_sub_chapters(
        self, level: int, depth: int, contents: list[ContentWithLayout] | None
    ) -> TextWithLayout | None:
        return BlockBreaker(
            level,
            self._structural_info.level_splitter(depth),
            self._context,
            sublevel_depth=depth + 1,
            sublevel_label=self._structural_info.level_names[depth],
            continue_callback=self.continue_chapter,
            # Only the top level chapter is broken with all its pages: the text
            # of any other chapter goes on in the pages that follow
            carries_trailing_name_out=depth > 1,
        ).break_into_sublevels(contents)

    def break_paragraphs(
        self, level: int, contents: list[ContentWithLayout] | None = None
    ) -> None:
        """The level can be of any depth: a top level chapter that holds
        sub-chapters, or a sub-chapter of the last level."""
        BlockBreaker(
            level,
            self._structural_info.lowest_level_to_paragraph_splitter(),
            self._context,
        ).break_into_sublevels(contents)
