from .Model import (
    BlockQuoteParagraph,
    DocumentHierarchicalLevel,
    Paragraph,
)
from .DiagnosticsReporter import DiagnosticsReporter
from .DroppedElementNote import DroppedElementNote
from .typo_rules import BlockquoteRepeatingParagraphIsDropped


class BlockquoteDeduplicator:
    """Drops the blockquotes that merely repeat the text of a paragraph.

    A pull quote of a book page is sometimes an exact copy of a few sentences
    of the running text (the other pull quotes are paraphrases that carry their
    own content and are thus kept). Such a repeated blockquote is dropped, the
    paragraph of the running text being the one that is kept.

    A blockquote is a duplicate when, up to normalization, its text is made of
    one or more consecutive *complete* sentences of a paragraph. That is, the
    match must start and end on sentence boundaries of the paragraph (this
    covers a prefix of the paragraph, sentences in its middle, and the whole
    paragraph) so that a blockquote is never dropped just because its words
    happen to be part of a longer sentence. Sentences of the blockquote itself
    are not required to be tokenized like the ones of the paragraph: only the
    concatenation of their text counts.

    The paragraph must be found on the page of the blockquote, on its previous
    page or on its next page (and nowhere else). Blockquotes are only compared
    to paragraphs, never to other blockquotes.

    This is meant to be applied once the paragraphs spreading over two pages
    were reconstituted (see ParagraphMerger).
    """

    def __init__(
        self,
        rule: BlockquoteRepeatingParagraphIsDropped | None = None,
        diagnostics: DiagnosticsReporter | None = None,
    ) -> None:
        # The rule BlockquoteRepeatingParagraphIsDropped, handed over by the
        # structural information when the document holds it. Without it no
        # blockquote is dropped.
        self._rule = rule
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        # The notes of the blockquotes dropped (the markdown tells where)
        self.notes: list[DroppedElementNote] = []

    def _collect_paragraphs(self, level: DocumentHierarchicalLevel) -> list[Paragraph]:
        return [
            leaf
            for leaf in level.leaves_in_reading_order()
            if isinstance(leaf, Paragraph)
        ]

    @staticmethod
    def _get_page_numbers(paragraph: Paragraph) -> set[int]:
        """Pages on which a paragraph lies (more than one when it spreads over
        two pages)."""
        page_numbers = {paragraph.page_layout.page_number}
        for sentence in paragraph.get_sentences() or []:
            page_numbers.add(sentence.page_layout.page_number)
        return page_numbers

    def remove_duplicated_blockquotes(self, document) -> None:
        self.notes = []
        if self._rule is None:
            return
        paragraphs = []
        for chapter in document.get_chapters():
            paragraphs += self._collect_paragraphs(chapter)

        candidates_per_page = self._candidates_per_page(paragraphs)
        duplicated_blockquotes = self._duplicated_blockquotes(
            paragraphs, candidates_per_page
        )

        dropped_ids = {id(blockquote) for blockquote in duplicated_blockquotes}
        for blockquote in duplicated_blockquotes:
            self.notes.append(self._note_of_dropped(blockquote, dropped_ids))
        for blockquote in duplicated_blockquotes:
            parent = blockquote.owning_hierarchical_level
            parent.remove_sublevel(blockquote)
            parent.renumber_sublevels()

    @staticmethod
    def _candidates_per_page(paragraphs: list) -> dict[int, list[Paragraph]]:
        """The paragraphs (blockquotes left aside) that a blockquote may repeat,
        by each page that they are on."""
        candidates_per_page: dict[int, list[Paragraph]] = {}
        for paragraph in paragraphs:
            if isinstance(paragraph, BlockQuoteParagraph):
                continue
            if not paragraph.get_sentences():
                continue
            for page_number in BlockquoteDeduplicator._get_page_numbers(paragraph):
                candidates_per_page.setdefault(page_number, []).append(paragraph)
        return candidates_per_page

    def _duplicated_blockquotes(
        self, paragraphs: list, candidates_per_page: dict[int, list[Paragraph]]
    ) -> list[BlockQuoteParagraph]:
        """The blockquotes that repeat, in whole sentences, a paragraph of their
        page or of the page before or after."""
        duplicated_blockquotes = []
        for blockquote in paragraphs:
            if not isinstance(blockquote, BlockQuoteParagraph):
                continue
            if not blockquote.get_sentences():
                continue
            normalized_blockquote = self._rule.normalize(
                "".join(sentence.text for sentence in blockquote.get_sentences())
            )
            if not normalized_blockquote:
                continue
            blockquote_page_number = blockquote.page_layout.page_number
            for page_number in (
                blockquote_page_number - 1,
                blockquote_page_number,
                blockquote_page_number + 1,
            ):
                if any(
                    self._rule.is_made_of_whole_sentences(
                        normalized_blockquote, paragraph
                    )
                    for paragraph in candidates_per_page.get(page_number, [])
                ):
                    duplicated_blockquotes.append(blockquote)
                    break
        return duplicated_blockquotes

    def _note_of_dropped(
        self, blockquote: BlockQuoteParagraph, dropped_ids: set[int]
    ) -> DroppedElementNote:
        """The note that takes the place of a blockquote that is dropped."""
        # Rule BlockquoteRepeatingParagraphIsDropped (its trap: what is
        # dropped is reported with its page, and by a note in the markdown)
        self._diagnostics.debug(
            f"Dropping blockquote duplicating a paragraph (page "
            f"{blockquote.page_layout.page_number + 1}): "
            f"{blockquote.get_document_reference_long()}"
        )
        parent = blockquote.owning_hierarchical_level
        # The elements that stay around the blockquote: its neighbours that
        # are not dropped themselves
        siblings = parent.get_sublevels()
        position = siblings.index(blockquote)
        staying_after = [
            sibling
            for sibling in siblings[position + 1 :]
            if id(sibling) not in dropped_ids
        ]
        staying_before = [
            sibling for sibling in siblings[:position] if id(sibling) not in dropped_ids
        ]
        return DroppedElementNote(
            page_layout=blockquote.page_layout,
            note=self._rule.NOTE,
            before=staying_after[0] if staying_after else None,
            after=staying_before[-1] if staying_before else None,
        )
