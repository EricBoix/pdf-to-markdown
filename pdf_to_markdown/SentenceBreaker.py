import re

import nltk

from .TextSanitizer import TextSanitizer


class SentenceBreaker:
    """Breaks the text of a paragraph into its sentences.

    The text is expected to be ASCII already (but for the characters that no
    folding covers, see the rule DiacriticsFoldToBaseLetters), with its ellipses
    spelled "..." (that is what the TextExtractor produces, see there). The sentences
    come out with their newlines and multiple whitespaces collapsed, and those
    holding an ambiguous apostrophe framed (see
    TextSanitizer.frame_sentences_if_unbalanced).

    Only the text given is needed: nothing of the document tree, nor of a
    structural information. The breaker can thus be used wherever text has to
    be cut into the sentences that the document model holds.
    """

    # A run of whitespace between two words of a sentence
    _WHITESPACE_RUN = re.compile(r"\s+")

    @staticmethod
    def break_into_sentences(
        paragraph_text: str, language: str = "english"
    ) -> list[str]:
        """The (non empty) sentences of the text of a paragraph, in order, as the
        tokenizer of NLTK cuts them in the language (see the rule
        SentencesEndWhereTheEnglishTokenizerSaysSo)."""
        return [
            sentence
            for sentence, _ in SentenceBreaker.break_into_sentences_with_line_ends(
                paragraph_text, language
            )
        ]

    @staticmethod
    def break_into_sentences_with_line_ends(
        paragraph_text: str, language: str = "english"
    ) -> list[tuple[str, frozenset[int]]]:
        """The sentences of break_into_sentences, each with the line ends that the
        printed text had in it (see the rule VerseLineEndsAreKept): the indexes of
        the words (as str.split() counts them in the sentence) that a newline
        followed. A newline that stands between two sentences is a line end after
        the last word of the first one. The texts of the sentences are those of
        break_into_sentences: the line ends change nothing to them.
        """
        raw_sentences = [
            sentence.strip()
            for sentence in nltk.tokenize.sent_tokenize(
                paragraph_text, language=language
            )
            if sentence.strip()
        ]
        # Each sentence is a substring of the text, in order: the whitespace that
        # separates it from the next one is what stands between the two
        starts: list[int] = []
        position = 0
        for sentence in raw_sentences:
            start = paragraph_text.find(sentence, position)
            starts.append(start)
            position = start + len(sentence)
        sentences = []
        for index, raw_sentence in enumerate(raw_sentences):
            normalized = TextSanitizer.normalize_newlines_and_multiple_whitespaces(
                raw_sentence
            )
            line_ends = SentenceBreaker._line_ends_inside(raw_sentence)
            if index + 1 < len(raw_sentences):
                gap = paragraph_text[
                    starts[index] + len(raw_sentence) : starts[index + 1]
                ]
                if "\n" in gap and normalized:
                    line_ends.add(len(normalized.split()) - 1)
            sentences.append((normalized, line_ends))
        # Boundary apostrophes from sentence splitting are preserved as-is.
        # They are meaningful fragments of the original quotation and must not
        # be stripped or re-injected. See TextSanitizer.frame_sentences_if_unbalanced
        # for the full rationale.
        texts = [text for text, _ in sentences]
        framed_texts = TextSanitizer.frame_sentences_if_unbalanced(texts)
        framed_sentences = []
        for (text, line_ends), framed_text in zip(sentences, framed_texts):
            shift = TextSanitizer.framing_word_count_before(framed_text, text)
            framed_sentences.append(
                (framed_text, frozenset(word + shift for word in line_ends))
            )
        return [(text, ends) for text, ends in framed_sentences if text]

    @staticmethod
    def _line_ends_inside(raw_sentence: str) -> set[int]:
        """The indexes of the words of a sentence that a newline follows."""
        line_ends: set[int] = set()
        word_index = 0
        position = 0
        for run in SentenceBreaker._WHITESPACE_RUN.finditer(raw_sentence):
            if run.start() > position:
                word_index += 1
            if (
                "\n" in run.group(0)
                and run.start() > 0
                and run.end() < len(raw_sentence)
            ):
                line_ends.add(word_index - 1)
            position = run.end()
        return line_ends
