"""The sentences of a paragraph are cut by the tokenizer of the language of the
book."""

import nltk
import pytest

from pdf_to_markdown import ConverterError, StructuralInfoBase
from pdf_to_markdown.typo_rules import SentencesEndWhereTheEnglishTokenizerSaysSo

RULE_NAME = "SentencesEndWhereTheEnglishTokenizerSaysSo"


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1


class _French(_Declaring):
    language = "french"


class TestRule:
    def test_the_sentences_of_a_paragraph_are_cut(self):
        rule = SentencesEndWhereTheEnglishTokenizerSaysSo()
        assert rule.break_into_sentences("It rains. The mind rests.") == [
            "It rains.",
            "The mind rests.",
        ]

    def test_the_tokenizer_of_the_language_is_asked(self, monkeypatch):
        asked_languages = []
        real_tokenizer = nltk.tokenize.sent_tokenize

        def spy(text, language="english"):
            asked_languages.append(language)
            return real_tokenizer(text, language=language)

        monkeypatch.setattr(nltk.tokenize, "sent_tokenize", spy)
        SentencesEndWhereTheEnglishTokenizerSaysSo("french").break_into_sentences(
            "Il pleut. L'esprit se repose."
        )
        assert asked_languages == ["french"]

    def test_a_language_without_tokenizer_is_refused_naming_it(self):
        with pytest.raises(ConverterError, match="'klingon'"):
            SentencesEndWhereTheEnglishTokenizerSaysSo("klingon")


class TestDeclaredByTheDocument:
    def test_a_document_is_in_english_by_default(self):
        assert _Declaring().rule_register.get(RULE_NAME).language == "english"

    def test_the_language_comes_from_the_structural_information(self):
        assert _French().rule_register.get(RULE_NAME).language == "french"
