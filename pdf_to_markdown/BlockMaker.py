from .DiagnosticsReporter import DiagnosticsReporter
from .Errors import ConverterError
from .FlowSentence import FlowSentence
from .PageLayout import PageLayout
from .ParagraphBlock import ParagraphBlock, ParagraphKind
from .Part import Part, PartKind
from .TableBlock import TableBlock
from .TableRegistry import SpanningCellText, TableContent
from .TextSanitizer import TextSanitizer
from .typo_rules import (
    SentencesEndWhereTheEnglishTokenizerSaysSo,
    VerseLineEndsAreKept,
)


class BlockMaker:
    """Makes the leaves of the flow (see Flow) out of what the breaking of the
    levels cuts: a paragraph, a blockquote, a caption or a box out of a part of
    the text, a table out of the registry. The one definition of how a part
    becomes a block: pure functions of the text, the rules of the book and the
    layout.

    The blocks are made with the id 0: the ids are given in reading order when
    the blocks are put in a flow (see docs/design_level_breaking.md).
    """

    # What a part of a level of paragraphs becomes
    _KINDS = {
        PartKind.PARAGRAPH: ParagraphKind.PARAGRAPH,
        PartKind.BLOCKQUOTE: ParagraphKind.BLOCKQUOTE,
        PartKind.CAPTION: ParagraphKind.CAPTION,
        PartKind.BOX: ParagraphKind.BOX,
    }

    def __init__(
        self, structural_info, diagnostics: DiagnosticsReporter | None = None
    ) -> None:
        self._structural_info = structural_info
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)

    @classmethod
    def kind_of(cls, part: Part) -> ParagraphKind:
        """The kind of paragraph that a part is (a table is none)."""
        if part.kind not in cls._KINDS:
            raise ConverterError(f"A part of kind {part.kind} is no paragraph.")
        return cls._KINDS[part.kind]

    @staticmethod
    def is_one_printed_line(part: Part) -> bool:
        """Whether the original document sets the paragraph as one printed line
        (see Paragraph.is_one_printed_line): the lines of a part are those of
        the text, a blockquote, a caption or a box is none."""
        return (
            part.kind is PartKind.PARAGRAPH
            and sum(1 for line in part.text.split("\n") if line.strip()) == 1
        )

    def sentences(
        self, text: str, layout: PageLayout, kind: ParagraphKind
    ) -> tuple[FlowSentence, ...]:
        """The sentences of the text of a paragraph, all on the layout of the
        paragraph."""
        # (The boundary apostrophes of the sentences are preserved as-is, see
        # SentenceBreaker.)
        # The line ends of the printed text are kept for a book that holds the
        # rule VerseLineEndsAreKept (see docs/rules_configurable.md).
        keeps_line_ends = (
            self._structural_info.rule_if_holds(VerseLineEndsAreKept.name) is not None
            and kind is ParagraphKind.PARAGRAPH
        )
        return tuple(
            FlowSentence(
                sentence_text,
                layout,
                line_ends if keeps_line_ends else frozenset(),
            )
            for sentence_text, line_ends in (
                self._sentence_rule().break_into_sentences_with_line_ends(text)
            )
        )

    def paragraph_block(
        self, part: Part, layout: PageLayout, depth: int
    ) -> ParagraphBlock:
        """The paragraph that a part of text is, held by a level of the depth."""
        kind = self.kind_of(part)
        return ParagraphBlock(
            0,
            kind,
            self.sentences(part.text, layout, kind),
            layout,
            depth,
            self.is_one_printed_line(part),
        )

    @staticmethod
    def sanitized_cell(cell_text: str) -> str:
        """The text of a cell of a table, with its newlines and multiple
        whitespaces normalized (a cell that spans stays one)."""
        sanitized_text = TextSanitizer.normalize_newlines_and_multiple_whitespaces(
            cell_text
        )
        if isinstance(cell_text, SpanningCellText):
            return SpanningCellText(sanitized_text)
        return sanitized_text

    @classmethod
    def table_block(
        cls, content: TableContent, layout: PageLayout, depth: int
    ) -> TableBlock:
        """The table that the registry holds under a name, held by a level of the
        depth: a table is not broken into sentences, its cell texts are
        sanitized."""
        return TableBlock(
            0,
            content.name,
            cls.sanitized_cell(content.caption) if content.caption else content.caption,
            content.has_column_headings,
            tuple(
                tuple(cls.sanitized_cell(cell) for cell in row) for row in content.rows
            ),
            layout,
            depth,
        )

    def _sentence_rule(self) -> SentencesEndWhereTheEnglishTokenizerSaysSo:
        """The implicit rule SentencesEndWhereTheEnglishTokenizerSaysSo (always
        true), from the rules of the structural information."""
        return self._structural_info.rule_register.get(
            "SentencesEndWhereTheEnglishTokenizerSaysSo"
        )
