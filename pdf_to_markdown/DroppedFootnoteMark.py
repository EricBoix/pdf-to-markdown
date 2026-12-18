import re
from dataclasses import dataclass

from .ConverterNote import ConverterNote


@dataclass(frozen=True)
class DroppedFootnoteMark:
    """A footnote mark that the rule FootnoteMarkIsDropped took out of the text of
    a page, with what stood around it so that the mark can be found again among
    the sentences of the document (see DroppedFootnoteMarkPlacer).

    The context is made of the letters only (lower case letters and digits, no
    whitespace nor punctuation): whatever happens to the text between its
    extraction and the sentences (lines joined, hyphens repaired, spaces
    collapsed), it reads the same.
    """

    # The index of the page, as TextExtractor numbers the pages
    page_number: int
    # What the mark said (the digits of the footnote reference)
    label: str
    # The letters of the text of the page that precede the mark, and those that
    # follow it (once the mark is dropped), empty at the start and at the end of
    # the page
    letters_before: str
    letters_after: str

    # How many letters of the text are kept on each side of the mark
    CONTEXT_LETTERS = 16

    _NOT_A_LETTER = re.compile(r"[^a-z0-9]")

    @classmethod
    def letters_of(cls, text: str) -> str:
        return cls._NOT_A_LETTER.sub("", text.lower())

    @property
    def context(self) -> str:
        """The letters around the mark, as they read in the text."""
        return self.letters_before + self.letters_after

    @staticmethod
    def comment_of(label: str) -> str:
        """The html comment that stands in the markdown where the mark was."""
        return ConverterNote.comment(f"footnote {label} dropped")
