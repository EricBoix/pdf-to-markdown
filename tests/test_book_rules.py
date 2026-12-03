"""A book may bring typographic rules of its own: they are registered, declared
and asked for like the rules of the package."""

import pytest

from pdf_to_markdown import ConverterError, StructuralInfoBase
from pdf_to_markdown.typo_rules import LowercaseTailContinues, TypoRule


class RepairsTheIlluminatedInitial(TypoRule):
    """A rule that only one book has."""


class _BringingARule(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    book_rules = (RepairsTheIlluminatedInitial(),)
    valid_rules = frozenset({"RepairsTheIlluminatedInitial"})


class _BringingARuleItDoesNotDeclare(_BringingARule):
    valid_rules = frozenset()


class _BringingARuleOfAPackageName(_BringingARule):
    class LowercaseTailContinues(TypoRule):
        pass

    book_rules = (LowercaseTailContinues(),)
    valid_rules = frozenset()


class _Plain(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1


class TestBookRules:
    def test_a_rule_of_the_book_is_registered(self):
        assert _BringingARule().rule_register.knows("RepairsTheIlluminatedInitial")

    def test_a_document_that_declares_it_holds_it(self):
        rule = _BringingARule().rule_if_holds("RepairsTheIlluminatedInitial")
        assert isinstance(rule, RepairsTheIlluminatedInitial)

    def test_a_document_that_does_not_declare_it_does_not_hold_it(self):
        structural_info = _BringingARuleItDoesNotDeclare()
        assert structural_info.rule_if_holds("RepairsTheIlluminatedInitial") is None

    def test_a_rule_of_the_book_cannot_take_the_name_of_a_rule_of_the_package(self):
        with pytest.raises(ConverterError, match="registered twice"):
            _BringingARuleOfAPackageName()

    def test_the_rules_of_the_package_stay_known(self):
        assert _BringingARule().rule_register.get("LowercaseTailContinues")

    def test_a_document_brings_no_rule_by_default(self):
        assert _Plain.book_rules == ()
        assert not _Plain().rule_register.knows("RepairsTheIlluminatedInitial")
