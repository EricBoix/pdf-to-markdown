from .ImplicitListAnnotator import (
    ImplicitListAnnotator,
    ImplicitListRole,
    ImplicitListSpan,
)
from .Model import BoxParagraph, DocumentHierarchicalLevel, Paragraph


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

    def arrange(self, level: DocumentHierarchicalLevel) -> None:
        """Arrange the paragraphs of the level, and of the levels under it."""
        sublevels = level.get_sublevels() or []
        for sublevel in sublevels:
            if not isinstance(sublevel, Paragraph) and isinstance(
                sublevel, DocumentHierarchicalLevel
            ):
                self.arrange(sublevel)
        if not any(self._is_arranged(sublevel) for sublevel in sublevels):
            return
        self._cut_glued_items(level)
        self._merge_continuations(level)
        level.renumber_sublevels()

    @staticmethod
    def _is_arranged(sublevel) -> bool:
        """Whether a sublevel is a paragraph that may hold items: of the running
        text or of a box (a list of steps), no caption nor quotation."""
        return type(sublevel) in (Paragraph, BoxParagraph)

    def _cut_glued_items(self, level: DocumentHierarchicalLevel) -> None:
        sublevels = level.get_sublevels()
        spans = self._annotator.find_spans(level.implicit_list_entries())
        # From the last paragraph to the first one: cutting a paragraph shifts
        # the ones that follow it.
        for index in reversed(range(len(sublevels))):
            paragraph = sublevels[index]
            if not self._is_arranged(paragraph):
                continue
            enclosing = [span for span in spans if span.holds(index)]
            if not enclosing:
                continue
            innermost = max(enclosing, key=lambda span: span.first_index)
            if innermost.cuts_paragraphs:
                self._cut(level, paragraph, innermost)

    def _cut(
        self,
        level: DocumentHierarchicalLevel,
        paragraph: Paragraph,
        span: ImplicitListSpan,
    ) -> None:
        """Cut the paragraph before each of its sentences, but the first, that
        starts an item."""
        # (A copy: the sentences are moved out of the paragraph)
        sentences = list(paragraph.get_sentences())
        cuts = [
            position
            for position in range(1, len(sentences))
            if self._annotator.starts_an_item_in(
                span,
                sentences[position].text,
                sentences[position].page_layout.page_number,
            )
        ]
        if not cuts:
            return
        bounds = cuts + [len(sentences)]
        following_paragraphs = []
        for first, after_last in zip(cuts, bounds[1:]):
            new_paragraph = Paragraph(sentences[first].page_layout.__copy__())
            self._move_sentences(sentences[first:after_last], paragraph, new_paragraph)
            following_paragraphs.append(new_paragraph)
        position = level.sublevels.index(paragraph) + 1
        for offset, new_paragraph in enumerate(following_paragraphs):
            level.sublevels.insert(position + offset, new_paragraph)
            new_paragraph.set_owning_hierarchical_level(level)

    def _merge_continuations(self, level: DocumentHierarchicalLevel) -> None:
        sublevels = list(level.get_sublevels())
        placements = self._annotator.heuristic_annotate(level.implicit_list_entries())
        item = None
        for sublevel, placement in zip(sublevels, placements):
            if placement.role is ImplicitListRole.ITEM:
                item = sublevel
            elif (
                placement.role is ImplicitListRole.CONTINUATION
                and self._is_arranged(item)
                and type(item) is type(sublevel)
            ):
                # (The original indentation of the line is dropped: the line is
                # placed on the item, not at its original column)
                for sentence in sublevel.get_sentences():
                    sentence.text = sentence.text.lstrip()
                self._move_sentences(sublevel.get_sentences(), sublevel, item)
                level.remove_sublevel(sublevel)
            else:
                item = None

    @staticmethod
    def _move_sentences(
        sentences: "list", source: Paragraph, target: Paragraph
    ) -> None:
        """Move the sentences from a paragraph to the end of another one."""
        for sentence in list(sentences):
            source.remove_sentence(sentence)
            target.add_sublevel(sentence)
        for paragraph in (source, target):
            paragraph.renumber_sublevels()
            paragraph.text = " ".join(
                sentence.text for sentence in paragraph.get_sentences()
            )
