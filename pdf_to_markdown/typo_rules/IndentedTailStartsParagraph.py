from ..Model import Sentence
from ..PageFirstLineIndentation import (
    PageFirstLineIndentation,
    PageFirstLineIndentationKind,
)
from .TypoRuleForMerge import TypoRuleForMerge
from .TypoRuleVerdict import TypoRuleVerdict


class IndentedTailStartsParagraph(TypoRuleForMerge):
    """A first line indented against the rest of its own paragraph begins a new
    paragraph: the tail, starting a page with such an indent, does not continue
    the head.

    The indentation is the one of the first printed line of the page, in
    whitespaces of the layout text (see PageFirstLineIndentation). The rule
    never says that a tail continues: a tail at the margin may continue the head
    or not (see docs/rules_configurable.md).

    Trap: an indented first line after a head without terminal punctuation and
    followed by a lowercase start (a cut sentence cannot start a paragraph: the
    wrapped line of a note is indented by a hanging indent).
    """

    def verdict(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> TypoRuleVerdict:
        if (
            page_first_line_indentation is not None
            and page_first_line_indentation.kind
            is PageFirstLineIndentationKind.FIRST_LINE_INDENT
        ):
            return TypoRuleVerdict.NEW_PARAGRAPH
        return TypoRuleVerdict.NO_OPINION

    def contradicted_by(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> bool:
        return (
            self.verdict(head, tail, page_first_line_indentation)
            is TypoRuleVerdict.NEW_PARAGRAPH
            and not self.ends_with_terminal_punctuation(head)
            and tail.text[:1].islower()
        )
