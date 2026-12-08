from ..Model import Sentence
from ..PageFirstLineIndentation import PageFirstLineIndentation
from .TypoRuleForMerge import TypoRuleForMerge
from .TypoRuleVerdict import TypoRuleVerdict


class CompleteHeadUppercaseTailStartsParagraph(TypoRuleForMerge):
    """A complete last sentence followed by an uppercase start on the next page
    begins a new paragraph.

    No trap yet: nothing in the text of the two sentences tells that such a
    page break is a continuation (a margin start might, but it was found
    unreliable, see docs/rules_possible.md, MarginStartContinues). The rule
    IndentedTailStartsParagraph, asked before the unpunctuated head, reads the
    indentation of the first line of the page.
    """

    def verdict(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> TypoRuleVerdict:
        if self.ends_with_terminal_punctuation(head) and tail.text[:1].isupper():
            return TypoRuleVerdict.NEW_PARAGRAPH
        return TypoRuleVerdict.NO_OPINION
