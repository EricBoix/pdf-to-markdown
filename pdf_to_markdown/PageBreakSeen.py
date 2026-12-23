from dataclasses import dataclass

from .FlowSentence import FlowSentence
from .PageFirstLineIndentation import PageFirstLineIndentation


@dataclass(frozen=True)
class PageBreakSeen:
    """A page break where the text of a page may continue the paragraph of the
    page before: the last sentence of the page before (head) and the first
    sentence of the page (tail), as ParagraphMerger asked the typographic rules
    about them. It is what a rule is evaluated on (see RuleRecommendation).

    The sentences are values (see FlowSentence): the merge that follows makes a
    new sentence of the two, it changes neither."""

    head: FlowSentence
    tail: FlowSentence
    # The indentation of the first printed line of the page of the tail (None
    # when it was not asked for, see ParagraphMerger)
    page_first_line_indentation: PageFirstLineIndentation | None = None
