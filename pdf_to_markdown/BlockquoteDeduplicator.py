from .ConverterNote import ConverterNote
from .DiagnosticsReporter import DiagnosticsReporter
from .Flow import Flow
from .PageRecord import PageRecord
from .ParagraphBlock import ParagraphBlock, ParagraphKind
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

    def drop(self, flow: Flow) -> Flow:
        """The flow without the blockquotes that repeat, in whole sentences, a
        paragraph of their page or of the page before or after, and with a record
        per blockquote dropped, after those that the flow already holds. The flow
        given is left as it is. Without the rule no blockquote is dropped.

        A record is anchored to the ids of the blocks that stay next to the
        blockquote (its neighbours under the same holder that are not dropped
        themselves): the one that followed it, the one that preceded it."""
        if self._rule is None:
            return flow
        paragraphs = [
            (index, block)
            for index, block in enumerate(flow.blocks)
            if isinstance(block, ParagraphBlock)
        ]
        duplicated = self._duplicated_in_flow(
            paragraphs, self._candidates_in_flow(paragraphs)
        )
        holders = flow.holder_indexes()
        records = [
            self._record_of_dropped_block(flow, holders, index, duplicated)
            for index in duplicated
        ]
        return Flow(
            tuple(
                block
                for index, block in enumerate(flow.blocks)
                if index not in duplicated
            ),
            flow.page_records + tuple(records),
        )

    @staticmethod
    def _page_numbers_of_block(block: ParagraphBlock) -> set[int]:
        """Pages on which a paragraph lies (more than one when it spreads over
        two pages)."""
        return {block.page_layout.page_number} | {
            sentence.page_layout.page_number for sentence in block.sentences
        }

    @classmethod
    def _candidates_in_flow(
        cls, paragraphs: list[tuple[int, ParagraphBlock]]
    ) -> dict[int, list[ParagraphBlock]]:
        """The paragraphs (blockquotes left aside) that a blockquote may repeat,
        by each page that they are on."""
        candidates_per_page: dict[int, list[ParagraphBlock]] = {}
        for _, block in paragraphs:
            if block.kind is ParagraphKind.BLOCKQUOTE or not block.sentences:
                continue
            for page_number in cls._page_numbers_of_block(block):
                candidates_per_page.setdefault(page_number, []).append(block)
        return candidates_per_page

    def _duplicated_in_flow(
        self,
        paragraphs: list[tuple[int, ParagraphBlock]],
        candidates_per_page: dict[int, list[ParagraphBlock]],
    ) -> list[int]:
        """The indexes of the blockquotes that repeat, in whole sentences, a
        paragraph of their page or of the page before or after."""
        duplicated: list[int] = []
        for index, blockquote in paragraphs:
            if blockquote.kind is not ParagraphKind.BLOCKQUOTE:
                continue
            if not blockquote.sentences:
                continue
            normalized_blockquote = self._rule.normalize(
                "".join(sentence.text for sentence in blockquote.sentences)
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
                        normalized_blockquote,
                        [sentence.text for sentence in paragraph.sentences],
                    )
                    for paragraph in candidates_per_page.get(page_number, [])
                ):
                    duplicated.append(index)
                    break
        return duplicated

    def _record_of_dropped_block(
        self,
        flow: Flow,
        holders: tuple[int | None, ...],
        index: int,
        duplicated: list[int],
    ) -> PageRecord:
        """The record that takes the place of a blockquote that is dropped."""
        blockquote = flow.blocks[index]
        # Rule BlockquoteRepeatingParagraphIsDropped (its trap: what is
        # dropped is reported with its page, and by a note in the markdown)
        self._diagnostics.debug(
            f"Dropping blockquote duplicating a paragraph (page "
            f"{blockquote.page_layout.page_number + 1}): "
            f"{ConverterNote.quoted(' '.join(s.text for s in blockquote.sentences)[:60])}"
        )
        # The elements that stay around the blockquote: its neighbours that
        # are not dropped themselves
        siblings = [
            sibling
            for sibling, holder in enumerate(holders)
            if holder == holders[index]
        ]
        position = siblings.index(index)
        staying_after = [
            sibling for sibling in siblings[position + 1 :] if sibling not in duplicated
        ]
        staying_before = [
            sibling for sibling in siblings[:position] if sibling not in duplicated
        ]
        return PageRecord.dropped_element(
            page_layout=blockquote.page_layout,
            note=self._rule.NOTE,
            before=flow.blocks[staying_after[0]].id if staying_after else None,
            after=flow.blocks[staying_before[-1]].id if staying_before else None,
        )
