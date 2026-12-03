import re

from .TypoRule import TypoRule


class UppercaseNameSplitAcrossLinesIsOneWord(TypoRule):
    """A newline between two capital letters, the second followed by a capital
    letter, is a split inside one word of a title in capitals ("GET\\nTING"), and
    the two pieces are glued.

    Implicit rule: a fact of the extractor, always true. The right-hand side must
    go on with a capital letter, otherwise a capitalized word starting a new line
    ("INTERLUDE\\nConscious") would be glued to the previous word.

    Action sites: LevelBreaker (the names of the sub-levels and the headings) and
    DocumentBreaker (the names of the chapters), through
    TextSanitizer.normalize_chapter_name.
    Trap: a glued word longer than any word of a title can be is reported with its
    name, since two words that stood on two lines ("THE\\nBREATH") are glued just
    the same.
    """

    configurable = False

    # The longest word that a title in capitals is expected to hold
    MAXIMUM_LETTERS_OF_A_WORD = 20

    _SPLIT = re.compile(r"([A-Z])\n([A-Z])(?=[A-Z])")
    _SPLIT_WORD = re.compile(r"[A-Za-z]*[A-Z]\n[A-Z](?=[A-Z])[A-Za-z]*")

    def join(self, raw_name: str) -> str:
        """The name with the words that a newline splits glued back."""
        return self._SPLIT.sub(r"\1\2", raw_name)

    def contradicted_by(self, raw_name: str) -> list[str]:
        """The words that the rule glued and that no title has: a trap, not a
        decision."""
        glued_words = (
            match.group(0).replace("\n", "")
            for match in self._SPLIT_WORD.finditer(raw_name)
        )
        return [
            word for word in glued_words if len(word) > self.MAXIMUM_LETTERS_OF_A_WORD
        ]
