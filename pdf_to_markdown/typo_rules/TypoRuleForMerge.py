import re
from abc import abstractmethod
from typing import ClassVar

from ..Model import Sentence
from ..PageFirstLineIndentation import PageFirstLineIndentation
from .TypoRule import TypoRule
from .TypoRuleVerdict import TypoRuleVerdict


class TypoRuleForMerge(TypoRule):
    """A rule deciding whether the text starting a page continues the paragraph
    that ends the previous page.

    It looks at the last sentence of the head (what ends the previous page) and
    at the first sentence of the tail (what starts the page). The rules are asked
    in a fixed order by ParagraphMerger, the first verdict that is not NO_OPINION
    decides.
    """

    kind: ClassVar[str] = "merge"

    # A sentence is complete when it ends with a terminal punctuation mark,
    # possibly followed by closing quotes or brackets. A footnote number ending
    # the last sentence of a page ("...in the same system.11") is taken away
    # before the rules are asked (rule FootnoteReferenceIsSetInASmallerSize).
    TERMINAL_PUNCTUATION: ClassVar[re.Pattern] = re.compile(r"[.!?…][\"'”’)\]]*$")

    @classmethod
    def ends_with_terminal_punctuation(cls, sentence: Sentence) -> bool:
        return bool(cls.TERMINAL_PUNCTUATION.search(sentence.text))

    @abstractmethod
    def verdict(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> TypoRuleVerdict:
        """What this rule says about the page break between head and tail.

        The page_first_line_indentation is the indentation of the first printed
        line of the page that the tail starts (None when it is not known): the
        rules that only read the text of the two sentences ignore it."""
        ...

    def contradicted_by(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> bool:
        """Whether this page break contradicts the rule, supposing it holds.

        A trap, not a decision: a document that declares the rule is warned
        about the page breaks that look wrong to it (it may have declared the
        rule by mistake). The default finds nothing to contradict.
        """
        return False

    def supported_by(
        self,
        head: Sentence,
        tail: Sentence,
        page_first_line_indentation: PageFirstLineIndentation | None = None,
    ) -> bool:
        """Whether this page break is an instance of the rule (the rule decides
        it and nothing contradicts it)."""
        return self.verdict(
            head, tail, page_first_line_indentation
        ) is not TypoRuleVerdict.NO_OPINION and not self.contradicted_by(
            head, tail, page_first_line_indentation
        )
