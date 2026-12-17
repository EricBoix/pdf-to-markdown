import nltk

from ..Errors import ConverterError
from ..SentenceBreaker import SentenceBreaker
from .TypoRule import TypoRule


class SentencesEndWhereTheEnglishTokenizerSaysSo(TypoRule):
    """The boundaries between the sentences of a paragraph are those that the
    sentence tokenizer of NLTK finds for the language of the book.

    Implicit rule: the way the converter cuts a paragraph, always true. The
    language is a fact of the book, declared in the class attribute `language` of
    its structural information (English by default); the slug keeps the name the
    rule was accepted under. The rules that tell whether a sentence is complete
    (TypoRuleForMerge.TERMINAL_PUNCTUATION) read the marks of the Latin scripts
    whatever the language is.

    Action site: DocumentBuilder.break_paragraph_into_sentences.
    Trap: a language for which NLTK has no tokenizer is refused when the rule is
    built, naming the language, instead of failing on the first paragraph.
    """

    configurable = False

    def __init__(self, language: str = "english") -> None:
        self.language = language
        try:
            nltk.data.find(f"tokenizers/punkt_tab/{language}")
        except LookupError as lookup_error:
            raise ConverterError(
                f"SentencesEndWhereTheEnglishTokenizerSaysSo: NLTK has no sentence "
                f"tokenizer for the language {language!r} (class attribute "
                f"language of the structural information)."
            ) from lookup_error

    def break_into_sentences(self, paragraph_text: str) -> list[str]:
        """The (non empty) sentences of the text of a paragraph, in order."""
        return SentenceBreaker.break_into_sentences(paragraph_text, self.language)

    def break_into_sentences_with_line_ends(
        self, paragraph_text: str
    ) -> list[tuple[str, frozenset[int]]]:
        """The sentences of break_into_sentences, each with the indexes of its
        words that a printed line end follows (see the rule
        VerseLineEndsAreKept)."""
        return SentenceBreaker.break_into_sentences_with_line_ends(
            paragraph_text, self.language
        )
