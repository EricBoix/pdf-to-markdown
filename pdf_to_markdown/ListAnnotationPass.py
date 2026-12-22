from .ConversionSettings import ConversionSettings
from .ImplicitListAnnotator import ImplicitListAnnotator
from .Model import (
    DocumentHierarchicalLevel,
    MesoChapter,
    Paragraph,
    Table,
    TopLevelChapter,
)
from .NumberedListAnnotator import NumberedListAnnotator


class ListAnnotationPass:
    """Tell each paragraph of a document its place in the lists, before the
    document is written to markdown.

    On each chapter, whatever its depth, the implicit lists (see
    ImplicitListAnnotator) come first and the numbered lists (see
    NumberedListAnnotator) second: the numbered one is told which paragraphs are
    the lettered items of an implicit list, they are no numbered items.

    The placements are written on the paragraphs (and tables): the writing of the
    markdown reads them (see Paragraph). A pass of the construction of a document,
    like ImplicitListItemArranger: run once the document is final, by the
    DocumentBuilder and by MarkdownToDocument.
    """

    def __init__(self, settings: ConversionSettings) -> None:
        """:param settings: what is annotated (see ConversionSettings)."""
        self._settings = settings

    def annotate(self, document) -> None:
        """Annotate every chapter of the document."""
        for chapter in document.get_chapters():
            self._annotate_chapter(chapter)

    def _annotate_chapter(self, chapter) -> None:
        if not chapter.sublevels:
            return
        sublevels = chapter.get_sublevels()
        implicit_placements = self._annotate_implicit_lists(chapter, sublevels)
        self._annotate_numbered_lists(sublevels, implicit_placements)
        for sublevel in sublevels:
            if isinstance(sublevel, (TopLevelChapter, MesoChapter)):
                self._annotate_chapter(sublevel)

    def _annotate_implicit_lists(
        self, chapter: DocumentHierarchicalLevel, sublevels: list
    ) -> list:
        """Tell each paragraph its place in the lists of this chapter that the
        original document sets without the markers of markdown, to write them
        as tight lists. Return the placement of each sublevel (None when
        the document declares no list)."""
        if not self._settings.implicit_list_declarations:
            return [None] * len(sublevels)
        placements = ImplicitListAnnotator(
            self._settings.implicit_list_declarations, self._settings.page_geometries
        ).heuristic_annotate(chapter.implicit_list_entries())
        for sublevel, placement in zip(sublevels, placements):
            if isinstance(sublevel, Paragraph):
                sublevel.implicit_list_placement = placement
        return placements

    def _annotate_numbered_lists(
        self, sublevels: list, implicit_placements: list
    ) -> None:
        """Tell each paragraph its place in the numbered lists of this chapter.
        Nothing is done when the document has the numbered list heuristics
        disabled."""
        if not self._settings.numbered_list_heuristics_enabled:
            return
        # (A page break is transparent: a numbered list goes on across it.)
        paragraph_texts = [
            ListAnnotationPass._get_text_for_list_heuristics(sublevel)
            for sublevel in sublevels
        ]
        lettered_flags = [
            placement is not None and placement.lettered
            for placement in implicit_placements
        ]
        placements = NumberedListAnnotator().heuristic_annotate(
            paragraph_texts, lettered_flags
        )
        for sublevel, placement in zip(sublevels, placements):
            if isinstance(sublevel, (Paragraph, Table)):
                sublevel.numbered_list_placement = placement

    @staticmethod
    def _get_text_for_list_heuristics(sublevel) -> "str | object | None":
        """What the NumberedListAnnotator is told about a sublevel."""
        if isinstance(sublevel, Paragraph):
            return sublevel.get_markdown_text()
        if isinstance(sublevel, Table):
            return NumberedListAnnotator.TABLE_SIBLING
        # Any other sibling (e.g. a sub-chapter) ends the lists.
        return None
