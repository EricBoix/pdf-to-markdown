"""The listing of the rules of a document, as a tool needs it."""

import json

from pdf_to_markdown import RuleListing, StructuralInfoBase, print_rules
from pdf_to_markdown.typo_rules import TypoRule


class RepairsTheIlluminatedInitial(TypoRule):
    """A rule that only one book has.

    Its second paragraph is not part of the statement.
    """


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset({"LowercaseTailContinues", "RepairsTheIlluminatedInitial"})
    rejected_rules = frozenset({"UnpunctuatedHeadContinues"})
    book_rules = (RepairsTheIlluminatedInitial(),)


def _entry(entries, slug):
    return next(entry for entry in entries if entry["slug"] == slug)


class TestEntries:
    entries = RuleListing(_Declaring()).entries()

    def test_every_rule_of_the_register_is_listed(self):
        register = _Declaring().rule_register
        assert {entry["slug"] for entry in self.entries} == {
            rule.name for rule in register.all()
        }

    def test_a_declared_rule_holds_a_rejected_rule_does_not(self):
        assert _entry(self.entries, "LowercaseTailContinues")["status"] == "holds"
        assert (
            _entry(self.entries, "UnpunctuatedHeadContinues")["status"]
            == "does_not_hold"
        )

    def test_a_rule_that_the_document_does_not_mention_is_unknown(self):
        assert _entry(self.entries, "CompleteHeadUppercaseTailStartsParagraph")[
            "status"
        ] == ("unknown")

    def test_an_implicit_rule_always_holds(self):
        entry = _entry(self.entries, "HeadingIsOnItsPrintedPage")
        assert entry["implicit"] is True
        assert entry["status"] == "holds"

    def test_the_kinds_of_the_rules(self):
        assert _entry(self.entries, "LowercaseTailContinues")["kind"] == "merge"
        assert _entry(self.entries, "DiacriticsFoldToBaseLetters")["kind"] == (
            "character"
        )
        assert _entry(self.entries, "CaptionIsSetInACaptionFont")["kind"] == "other"

    def test_a_rule_of_the_book_has_its_origin(self):
        assert _entry(self.entries, "RepairsTheIlluminatedInitial")["origin"] == "book"
        assert _entry(self.entries, "LowercaseTailContinues")["origin"] == "package"

    def test_the_statement_is_the_first_paragraph_on_one_line(self):
        assert (
            _entry(self.entries, "RepairsTheIlluminatedInitial")["statement"]
            == "A rule that only one book has."
        )


class TestJson:
    def test_the_json_holds_the_entries(self):
        listing = RuleListing(_Declaring())
        assert json.loads(listing.to_json()) == listing.entries()

    def test_print_rules_writes_the_json_on_the_standard_output(self, capsys):
        print_rules(_Declaring())
        assert (
            json.loads(capsys.readouterr().out) == RuleListing(_Declaring()).entries()
        )
