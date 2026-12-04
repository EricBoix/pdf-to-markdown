from dataclasses import dataclass

from .Model import Sentence


@dataclass(frozen=True)
class PageBreakSeen:
    """A page break where the text of a page may continue the paragraph of the
    page before: the last sentence of the page before (head) and the first
    sentence of the page (tail), as ParagraphMerger asked the typographic rules
    about them. It is what a rule is evaluated on (see RuleRecommendation).

    The sentences are copies, taken when the rules were asked: the merge that
    follows glues the tail to the head and would change what the rules read."""

    head: Sentence
    tail: Sentence

    @classmethod
    def of(cls, head: Sentence, tail: Sentence) -> "PageBreakSeen":
        """The page break between a head and a tail, with copies of both."""
        return cls(
            Sentence(head.text, head.page_layout.__copy__()),
            Sentence(tail.text, tail.page_layout.__copy__()),
        )
