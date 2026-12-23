from dataclasses import replace
from typing import Sequence

from .DiagnosticsReporter import DiagnosticsReporter
from .DroppedFootnoteMark import DroppedFootnoteMark
from .Flow import Flow
from .FlowSentence import FlowSentence
from .ParagraphBlock import ParagraphBlock


class DroppedFootnoteMarkPlacer:
    """Records in the sentences of a flow of blocks where the footnote marks that
    the rule FootnoteMarkIsDropped dropped stood (see
    FlowSentence.dropped_footnote_marks), so that the markdown written with the
    debug comments tells it.

    The marks are dropped from the text of the pages, long before the sentences
    exist. Each carries the letters that surrounded it (see DroppedFootnoteMark):
    the letters of the sentences of the document, read in order, are searched for
    them, the marks being taken in the order in which they were dropped. A mark
    that stands at the end of a sentence belongs to that sentence (the reference
    of "mindfulness.3 This is" follows the sentence that ends at "mindfulness.").

    It is a pass of its own, the last one but the rules of the whole document
    (see DocumentBuilder.build_document): the text of the sentences is final (the
    marks are placed after the words that a rule repaired, as they are counted in
    the words of the final text).
    A mark that ends a paragraph, a section or a page is followed by text that is
    none of the sentences (the title of the next section, a caption): it is then
    found by the letters that precede it alone; one that follows a title or a
    typo that the book fixed, by the letters that follow it alone.
    Trap: a mark whose context is not found in the sentences (the text around it
    was changed, or dropped with its section) is reported as a warning and not
    written.
    """

    def __init__(self, diagnostics: DiagnosticsReporter | None = None) -> None:
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)

    def place(self, flow: Flow, dropped_marks: Sequence[DroppedFootnoteMark]) -> Flow:
        """The flow whose sentences carry their marks (the flow given is left as
        it is, and so is it when there is no mark)."""
        if not dropped_marks:
            return flow
        sentences = [
            sentence
            for block in flow.blocks
            if isinstance(block, ParagraphBlock)
            for sentence in block.sentences
        ]
        stream = ""
        # Where each sentence ends in the letters of the document
        sentence_ends: list[int] = []
        for sentence in sentences:
            stream += DroppedFootnoteMark.letters_of(sentence.text)
            sentence_ends.append(len(stream))
        placed: dict[int, list[tuple[int, str]]] = {}
        cursor = 0
        for mark in dropped_marks:
            position = self._position_of(mark, stream, cursor)
            if position is None:
                self._diagnostics.warn(
                    f"The footnote {mark.label} dropped from page "
                    f"{mark.page_number + 1} cannot be placed: the text around "
                    f"it is not in the sentences of the document."
                )
                continue
            cursor = position
            sentence_index = next(
                index for index, end in enumerate(sentence_ends) if end >= position
            )
            start = sentence_ends[sentence_index - 1] if sentence_index else 0
            placed.setdefault(sentence_index, []).append(
                (
                    self._words_before(sentences[sentence_index], position - start),
                    mark.label,
                )
            )
        sentence_index = 0
        blocks = []
        for block in flow.blocks:
            if isinstance(block, ParagraphBlock):
                block = replace(
                    block,
                    sentences=tuple(
                        (
                            replace(
                                sentence,
                                dropped_footnote_marks=tuple(
                                    placed.get(sentence_index + offset, ())
                                ),
                            )
                            if sentence_index + offset in placed
                            else sentence
                        )
                        for offset, sentence in enumerate(block.sentences)
                    ),
                )
                sentence_index += len(block.sentences)
            blocks.append(block)
        return Flow(tuple(blocks), flow.page_records)

    @staticmethod
    def _position_of(mark: DroppedFootnoteMark, stream: str, cursor: int) -> int | None:
        """Where the mark stood in the letters of the document: after the
        position of the previous mark when the context is found there, else
        anywhere. The text that follows a mark may be none of the sentences (the
        title of the next section, a caption, a table): the letters before it
        are then looked for, after the previous mark only. So are the letters
        after it when the letters before it are no longer in the sentences (they
        end a title, or the book fixed a typo among them)."""
        if not mark.context:
            return None
        for start in (cursor, 0):
            found = stream.find(mark.context, max(0, start - len(mark.letters_before)))
            if found >= 0:
                return found + len(mark.letters_before)
        if mark.letters_before:
            found = stream.find(
                mark.letters_before, max(0, cursor - len(mark.letters_before))
            )
            if found >= 0:
                return found + len(mark.letters_before)
        if mark.letters_after:
            found = stream.find(mark.letters_after, cursor)
            if found >= 0:
                return found
        return None

    @staticmethod
    def _words_before(sentence: FlowSentence, letters_before: int) -> int:
        """The number of words of the sentence that end within the first letters
        of it."""
        words_before = 0
        letters = 0
        for word in sentence.text.split(" "):
            letters += len(DroppedFootnoteMark.letters_of(word))
            if letters > letters_before:
                break
            words_before += 1
        return words_before
