import inspect
import json

from .StructuralInfoBase import StructuralInfoBase
from .typo_rules import TypoRule, TypoRuleForCharacters, TypoRuleForMerge


class RuleListing:
    """The typographic rules that a document knows, and what it declares about
    each of them: what a tool needs to list them (see `print_rules` in Traces,
    called by the converter of a document that is asked for its rules).

    For each rule:
    - slug: the name of the rule (the name of its class);
    - origin: "package" for the rules of pdf-to-markdown, "book" for the rules that
      the document brings (StructuralInfoBase.book_rules);
    - kind: "merge" (decides whether a page continues a paragraph), "character"
      (folds characters) or "other";
    - implicit: True for a rule that always holds (a design choice of the
      converter, a document never declares it);
    - status: what the document declares: "holds", "does_not_hold" or "unknown"
      (see TypoRuleStatus);
    - statement: the first paragraph of the documentation of the rule.
    """

    def __init__(self, structural_info: StructuralInfoBase) -> None:
        self._structural_info = structural_info

    @staticmethod
    def _kind_of(rule: TypoRule) -> str:
        if isinstance(rule, TypoRuleForMerge):
            return "merge"
        if isinstance(rule, TypoRuleForCharacters):
            return "character"
        return "other"

    @staticmethod
    def statement_of(rule: TypoRule) -> str:
        """The first paragraph of the documentation of the rule, on one line."""
        documentation = inspect.getdoc(type(rule)) or ""
        first_paragraph = documentation.split("\n\n", 1)[0]
        return " ".join(first_paragraph.split())

    def entries(self) -> list[dict]:
        book_rule_names = {rule.name for rule in self._structural_info.book_rules}
        return [
            {
                "slug": rule.name,
                "origin": "book" if rule.name in book_rule_names else "package",
                "kind": self._kind_of(rule),
                "implicit": not rule.configurable,
                "status": self._structural_info.rule_status(rule.name).value,
                "statement": self.statement_of(rule),
            }
            for rule in self._structural_info.rule_register.all()
        ]

    def to_json(self) -> str:
        return json.dumps(self.entries(), indent=2)
