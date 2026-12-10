import json
from collections import Counter

from .Model import Sentence
from .PageBreakSeen import PageBreakSeen
from .StructuralInfoBase import StructuralInfoBase
from .typo_rules import TypoRuleForMerge
from .typo_rules.TypoRuleVerdict import TypoRuleVerdict


class RuleRecommendation:
    """What the conversion of a document says about a typographic rule, the
    evidence for deciding whether the document should declare it (see
    StructuralInfoBase.valid_rules).

    Only the rules that decide whether a page continues the paragraph of the page
    before (TypoRuleForMerge) can be evaluated: the page breaks where the
    converter asked the rules about a head and a tail (see PageBreakSeen) are
    counted, for the rule:
    - applies: the rule has an opinion on the page break;
    - supported: it applies and nothing contradicts it;
    - contradicted: it applies and the page break looks wrong to it (the trap of
      the rule, see TypoRuleForMerge.contradicted_by), supposing it holds.
    The evidence is partial: it is the count of what the rule says, not a proof
    that the conversion is right. The other rules have a trap of their own that
    the conversion reports as a warning, which is not a count over page breaks.
    """

    MAXIMUM_EXAMPLES = 5
    # The characters kept of each side of a page break in an example
    EXAMPLE_LENGTH = 70

    def __init__(
        self,
        structural_info: StructuralInfoBase,
        page_breaks_seen: list[PageBreakSeen],
    ) -> None:
        self._structural_info = structural_info
        self._page_breaks_seen = page_breaks_seen

    @classmethod
    def of_converter(cls, converter) -> "RuleRecommendation":
        """The evidence given by the conversion that a converter has made of its
        document (the converter built the document, see ConverterBase)."""
        return cls(converter.structural_info, converter.page_breaks_seen())

    @classmethod
    def _page_of(cls, sentence: Sentence) -> dict:
        layout = sentence.page_layout
        return {"reader": layout.reader_page_number, "pdf": layout.page_number + 1}

    @classmethod
    def _example_of(cls, page_break: PageBreakSeen, verdict: TypoRuleVerdict) -> dict:
        return {
            "verdict": verdict.value,
            "head_page": cls._page_of(page_break.head),
            "head_end": page_break.head.text[-cls.EXAMPLE_LENGTH :],
            "tail_page": cls._page_of(page_break.tail),
            "tail_start": page_break.tail.text[: cls.EXAMPLE_LENGTH],
        }

    def for_rule(self, slug: str) -> dict:
        """The evidence about the rule (an unknown slug is an error, see
        TypoRuleRegister.get)."""
        rule = self._structural_info.rule_register.get(slug)
        recommendation = {
            "slug": slug,
            "kind": rule.kind,
            "implicit": not rule.configurable,
            "status": self._structural_info.rule_status(slug).value,
        }
        if not isinstance(rule, TypoRuleForMerge):
            return recommendation | {
                "evaluable": False,
                "reason": self._reason_not_evaluable(recommendation),
            }
        return recommendation | {"evaluable": True} | self._merge_evidence(rule)

    @staticmethod
    def _reason_not_evaluable(recommendation: dict) -> str:
        if recommendation["implicit"]:
            return (
                "an implicit rule always holds: there is nothing to recommend, and "
                "its trap (if any) is reported as a warning by the conversion"
            )
        if recommendation["kind"] == "character":
            return (
                "a rule folding characters acts on the text of each page, not on "
                "the page breaks: the characters that no folding covers are "
                "reported as warnings by the conversion"
            )
        return (
            "only the rules that decide whether a page continues a paragraph can "
            "be counted over the page breaks: the trap of this rule is reported as "
            "a warning by the conversion"
        )

    def _merge_evidence(self, rule: TypoRuleForMerge) -> dict:
        verdicts = Counter()
        supported_examples: list[dict] = []
        contradicted_examples: list[dict] = []
        supported = contradicted = 0
        for page_break in self._page_breaks_seen:
            verdict = rule.verdict(
                page_break.head, page_break.tail, page_break.page_first_line_indentation
            )
            if verdict is TypoRuleVerdict.NO_OPINION:
                continue
            verdicts[verdict.value] += 1
            if rule.contradicted_by(
                page_break.head, page_break.tail, page_break.page_first_line_indentation
            ):
                contradicted += 1
                examples = contradicted_examples
            else:
                supported += 1
                examples = supported_examples
            if len(examples) < self.MAXIMUM_EXAMPLES:
                examples.append(self._example_of(page_break, verdict))
        return {
            "page_breaks": len(self._page_breaks_seen),
            "applies": supported + contradicted,
            "verdicts": dict(verdicts),
            "supported": supported,
            "contradicted": contradicted,
            "supported_examples": supported_examples,
            "contradicted_examples": contradicted_examples,
        }

    def to_json(self, slug: str) -> str:
        return json.dumps(self.for_rule(slug), indent=2)
