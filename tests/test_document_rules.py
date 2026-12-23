"""The rules that act on the whole document, once it is built."""

from dataclasses import replace

import pytest

from pdf_to_markdown import Document, Flow, ParagraphBlock, TypoRuleForDocument

from .fixtures.fixture_structural_info import FixtureConverter, FixtureStructuralInfo
from .fixtures.generate_pdf import make_fixture_pdf


class _UppercasesEverySentence(TypoRuleForDocument):
    """A rule of a book, that acts on the text of the whole document."""

    def apply_to_flow(self, flow, diagnostics):
        return Flow(
            tuple(
                (
                    replace(
                        block,
                        sentences=tuple(
                            replace(sentence, text=sentence.text.upper())
                            for sentence in block.sentences
                        ),
                    )
                    if isinstance(block, ParagraphBlock)
                    else block
                )
                for block in flow.blocks
            ),
            flow.page_records,
        )


class _Holding(FixtureStructuralInfo):
    valid_rules = frozenset({"_UppercasesEverySentence"})
    book_rules = (_UppercasesEverySentence(),)


class _NotDeclaring(FixtureStructuralInfo):
    book_rules = (_UppercasesEverySentence(),)


@pytest.fixture
def pdf_path(tmp_path):
    path = tmp_path / "fixture.pdf"
    make_fixture_pdf(str(path))
    return str(path)


def _texts_of(document):
    return [
        sentence.text
        for chapter in document.get_chapters()
        for paragraph in chapter.get_sublevels()
        for sentence in paragraph.get_sentences()
    ]


class TestDocumentRules:
    def test_a_document_lists_the_rules_it_holds(self):
        assert [rule.name for rule in _Holding().document_rules()] == [
            "_UppercasesEverySentence"
        ]
        assert _NotDeclaring().document_rules() == []

    def test_a_held_rule_acts_on_the_document_once_it_is_built(self, pdf_path):
        document = Document("Fixture")
        FixtureConverter(pdf_path, document, _Holding()).get_document()
        texts = _texts_of(document)
        assert texts and all(text == text.upper() for text in texts)

    def test_a_rule_that_the_document_does_not_declare_does_not_act(self, pdf_path):
        document = Document("Fixture")
        FixtureConverter(pdf_path, document, _NotDeclaring()).get_document()
        assert any(text != text.upper() for text in _texts_of(document))
