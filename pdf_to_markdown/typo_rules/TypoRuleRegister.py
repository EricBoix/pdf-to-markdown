from typing import Iterable, Mapping

from ..Errors import ConverterError
from .CompleteHeadUppercaseTailStartsParagraph import (
    CompleteHeadUppercaseTailStartsParagraph,
)
from .BlockquoteRepeatingParagraphIsDropped import BlockquoteRepeatingParagraphIsDropped
from .BoxIsATitledBlockInACaptionFont import BoxIsATitledBlockInACaptionFont
from .CaptionIsSetInACaptionFont import CaptionIsSetInACaptionFont
from .DiacriticsFoldToBaseLetters import DiacriticsFoldToBaseLetters
from .FootnoteMarkIsDropped import FootnoteMarkIsDropped
from .FootnoteReferenceIsSetInASmallerSize import FootnoteReferenceIsSetInASmallerSize
from .TitleEndingAPageIsSetInATitleFont import (
    TitleEndingAPageIsSetInATitleFont,
)
from .LevelIsOnItsPrintedPage import LevelIsOnItsPrintedPage
from .IlluminatedLettering import IlluminatedLettering
from .IllustrationRepeatingBodyIsDropped import IllustrationRepeatingBodyIsDropped
from .KeyPointIsAPullQuote import KeyPointIsAPullQuote
from .LayoutTextCarriesIndentationAndColumns import (
    LayoutTextCarriesIndentationAndColumns,
)
from .IndentedTailStartsParagraph import IndentedTailStartsParagraph
from .LowercaseTailContinues import LowercaseTailContinues
from .MergeNeverCrossesAChapterOrSubChapter import (
    MergeNeverCrossesAChapterOrSubChapter,
)
from .NumberedItemStartingAPageIsNotAContinuation import (
    NumberedItemStartingAPageIsNotAContinuation,
)
from .ReadingOrderIsLineOrder import ReadingOrderIsLineOrder
from .RunningHeaderIsRemovedByPattern import RunningHeaderIsRemovedByPattern
from .SentencesEndWhereTheEnglishTokenizerSaysSo import (
    SentencesEndWhereTheEnglishTokenizerSaysSo,
)
from .SmileyGlyphsFoldToAnEmoticon import SmileyGlyphsFoldToAnEmoticon
from .SpacedEllipsisIsAnEllipsis import SpacedEllipsisIsAnEllipsis
from .TableBetweenInterruptsTheTextFlow import (
    TableBetweenInterruptsTheTextFlow,
)
from .TableRowCutHasEmptyCellAndLowercaseStart import (
    TableRowCutHasEmptyCellAndLowercaseStart,
)
from .TableRowIsOnItsPrintedPage import TableRowIsOnItsPrintedPage
from .TypoRule import TypoRule
from .TypoRuleForCharacters import TypoRuleForCharacters
from .TypoRuleForDocument import TypoRuleForDocument
from .TypoRuleForGeometry import TypoRuleForGeometry
from .TypoRuleForMerge import TypoRuleForMerge
from .UnpunctuatedHeadContinues import UnpunctuatedHeadContinues
from .UppercaseNameSplitAcrossLinesIsOneWord import (
    UppercaseNameSplitAcrossLinesIsOneWord,
)


class TypoRuleRegister:
    """The typographic rules the converter knows, by name."""

    def __init__(self, rules: Iterable[TypoRule]) -> None:
        self._rules: dict[str, TypoRule] = {}
        for rule in rules:
            self.add(rule)

    def add(self, rule: TypoRule) -> None:
        """Registers a rule, refused when a rule of the same name is already
        registered."""
        if rule.name in self._rules:
            raise ConverterError(
                f"The typographic rule {rule.name} is registered twice."
            )
        self._rules[rule.name] = rule

    @classmethod
    def default(
        cls,
        diacritic_foldings: Mapping[str, str] | None = None,
        caption_maximum_lines: int = 9,
        title_fonts_in_tenths: frozenset[tuple[str, int]] = frozenset(),
        footnote_reference_sizes_in_tenths: frozenset[int] = frozenset(),
        language: str = "english",
        book_rules: Iterable[TypoRule] = (),
    ) -> "TypoRuleRegister":
        """All the rules of the package. The order in which the rules for the merge
        of a paragraph cut by a page break are listed is the order in which
        ParagraphMerger asks them: the first verdict that is not NO_OPINION decides.

        The diacritics that DiacriticsFoldToBaseLetters folds are those a document
        declares (None: the default ones). A block of more lines than
        caption_maximum_lines, set in a caption font, is no caption (see
        BoxIsATitledBlockInACaptionFont). The title_fonts_in_tenths are those of the
        rule TitleEndingAPageIsSetInATitleFont, the footnote_reference_sizes_in_tenths
        those of the rule FootnoteReferenceIsSetInASmallerSize. The sentences are cut by the
        tokenizer of the language (see SentencesEndWhereTheEnglishTokenizerSaysSo).

        The book_rules are the rules that a book brings (see
        StructuralInfoBase.book_rules): registered after those of the package, and
        refused when one has the name of another."""
        register = cls(
            [
                LowercaseTailContinues(),
                IndentedTailStartsParagraph(),
                UnpunctuatedHeadContinues(),
                CompleteHeadUppercaseTailStartsParagraph(),
                ReadingOrderIsLineOrder(),
                SpacedEllipsisIsAnEllipsis(),
                DiacriticsFoldToBaseLetters(diacritic_foldings),
                SmileyGlyphsFoldToAnEmoticon(),
                CaptionIsSetInACaptionFont(),
                BoxIsATitledBlockInACaptionFont(caption_maximum_lines),
                TitleEndingAPageIsSetInATitleFont(title_fonts_in_tenths),
                FootnoteReferenceIsSetInASmallerSize(
                    footnote_reference_sizes_in_tenths
                ),
                LayoutTextCarriesIndentationAndColumns(),
                IllustrationRepeatingBodyIsDropped(),
                RunningHeaderIsRemovedByPattern(),
                IlluminatedLettering(),
                FootnoteMarkIsDropped(),
                KeyPointIsAPullQuote(),
                BlockquoteRepeatingParagraphIsDropped(),
                NumberedItemStartingAPageIsNotAContinuation(),
                TableRowCutHasEmptyCellAndLowercaseStart(),
                MergeNeverCrossesAChapterOrSubChapter(),
                TableBetweenInterruptsTheTextFlow(),
                UppercaseNameSplitAcrossLinesIsOneWord(),
                SentencesEndWhereTheEnglishTokenizerSaysSo(language),
                LevelIsOnItsPrintedPage(),
                TableRowIsOnItsPrintedPage(),
            ]
        )
        for book_rule in book_rules:
            register.add(book_rule)
        return register

    def knows(self, name: str) -> bool:
        return name in self._rules

    def get(self, name: str) -> TypoRule:
        if name not in self._rules:
            raise ConverterError(
                f"Unknown typographic rule {name!r}. Known rules: "
                f"{', '.join(sorted(self._rules))}."
            )
        return self._rules[name]

    def all(self) -> list[TypoRule]:
        return list(self._rules.values())

    def character_rules(self) -> list[TypoRuleForCharacters]:
        return [
            rule
            for rule in self._rules.values()
            if isinstance(rule, TypoRuleForCharacters)
        ]

    def document_rules(self) -> list[TypoRuleForDocument]:
        return [
            rule
            for rule in self._rules.values()
            if isinstance(rule, TypoRuleForDocument)
        ]

    def geometry_rules(self) -> list[TypoRuleForGeometry]:
        return [
            rule
            for rule in self._rules.values()
            if isinstance(rule, TypoRuleForGeometry)
        ]

    def merge_rules(self) -> list[TypoRuleForMerge]:
        return [
            rule for rule in self._rules.values() if isinstance(rule, TypoRuleForMerge)
        ]
