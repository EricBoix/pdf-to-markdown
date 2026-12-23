import re
from dataclasses import dataclass, replace
from enum import Enum
from functools import total_ordering


class ReferenceKind(Enum):
    """What a positional reference names."""

    DOCUMENT = "document"
    LEVEL = "level"
    PARAGRAPH = "paragraph"
    SENTENCE = "sentence"


@total_ordering
@dataclass(frozen=True)
class PositionalReference:
    """Where an element stands in a book, by its position and by nothing else: the
    one definition of what a reference is (see docs/design_positional_referencing.md
    and docs/design_semantic_model.md).

    - the `levels`: the numbers of the chapter, of its sub-chapter, of its
      section... down to the level that holds the element, each counted among the
      levels of the same holder (a tuple of integers from 1, empty for the
      document itself);
    - the `paragraph`: the number of a paragraph (or of a table) among the leaves
      of that level, from 1;
    - the `sentence`: the number of a sentence within its paragraph, from 1 (a
      sentence has a paragraph).

    One type names a sub-chapter (`3.2`), a paragraph (`3.2:5`) or a sentence
    (`3.2:5.1`). The page of an element, its title and its name are not part of
    the reference: the provenance stands next to it (see PageLayout), never in its
    equality.

    This module imports nothing from the package: the splitters and the docs
    server import it, and it may move into a package of its own.
    """

    levels: tuple[int, ...] = ()
    paragraph: int | None = None
    sentence: int | None = None

    # What the text form puts between the levels and the paragraph, and between
    # the paragraph and the sentence. The text of a reference is safe in a URL
    # path and in an html comment: digits and these two characters only.
    LEVEL_SEPARATOR = "."
    LEAF_SEPARATOR = ":"
    SENTENCE_SEPARATOR = "."

    _NUMBER = r"[1-9][0-9]*"

    def __post_init__(self) -> None:
        if not all(isinstance(number, int) and number >= 1 for number in self.levels):
            raise ValueError(
                f"The numbers of the levels of a reference start at 1: {self.levels}"
            )
        for name, number in (
            ("paragraph", self.paragraph),
            ("sentence", self.sentence),
        ):
            if number is not None and (not isinstance(number, int) or number < 1):
                raise ValueError(f"The {name} of a reference starts at 1: {number}")
        if self.sentence is not None and self.paragraph is None:
            raise ValueError("A sentence of a reference has a paragraph.")

    @property
    def kind(self) -> ReferenceKind:
        if self.sentence is not None:
            return ReferenceKind.SENTENCE
        if self.paragraph is not None:
            return ReferenceKind.PARAGRAPH
        return ReferenceKind.LEVEL if self.levels else ReferenceKind.DOCUMENT

    # --- Going down

    def level(self, number: int) -> "PositionalReference":
        """The reference of the sub-level that has this number among the levels
        of the level that this reference names."""
        self._require(ReferenceKind.LEVEL, ReferenceKind.DOCUMENT)
        return replace(self, levels=self.levels + (number,))

    def leaf(self, number: int) -> "PositionalReference":
        """The reference of the paragraph (or table) that has this number among
        the leaves of the level that this reference names."""
        self._require(ReferenceKind.LEVEL, ReferenceKind.DOCUMENT)
        return replace(self, paragraph=number)

    def sentence_of(self, number: int) -> "PositionalReference":
        """The reference of the sentence that has this number in the paragraph
        that this reference names."""
        self._require(ReferenceKind.PARAGRAPH)
        return replace(self, sentence=number)

    def _require(self, *kinds: ReferenceKind) -> None:
        if self.kind not in kinds:
            raise ValueError(
                f"A reference of kind {self.kind.value} has no such sub-reference."
            )

    # --- Going up

    def parent(self) -> "PositionalReference | None":
        """The reference of what holds the element: the paragraph of a sentence,
        the level of a paragraph, the level above a level. None for the document."""
        if self.sentence is not None:
            return replace(self, sentence=None)
        if self.paragraph is not None:
            return replace(self, paragraph=None)
        if self.levels:
            return replace(self, levels=self.levels[:-1])
        return None

    def is_ancestor_of(self, other: "PositionalReference") -> bool:
        """Whether the other reference names something that this one holds,
        however deep (a reference is not its own ancestor)."""
        ancestor = other.parent()
        while ancestor is not None:
            if ancestor == self:
                return True
            ancestor = ancestor.parent()
        return False

    # --- The text form

    @property
    def text(self) -> str:
        """The canonical text: the levels, then the paragraph and the sentence
        after the leaf separator ("3.2:5.1"); "" for the document."""
        text = self.LEVEL_SEPARATOR.join(str(number) for number in self.levels)
        if self.paragraph is not None:
            text += self.LEAF_SEPARATOR + str(self.paragraph)
            if self.sentence is not None:
                text += self.SENTENCE_SEPARATOR + str(self.sentence)
        return text

    def __str__(self) -> str:
        return self.text

    @classmethod
    def parse(cls, text: str) -> "PositionalReference":
        """The reference that a canonical text names. Anything else (a number that
        starts with a 0, an empty part, a letter, a space) is refused: one
        reference has one text."""
        number = cls._NUMBER
        pattern = re.compile(
            rf"(?P<levels>{number}(?:{re.escape(cls.LEVEL_SEPARATOR)}{number})*)?"
            rf"(?:{re.escape(cls.LEAF_SEPARATOR)}(?P<paragraph>{number})"
            rf"(?:{re.escape(cls.SENTENCE_SEPARATOR)}(?P<sentence>{number}))?)?"
        )
        match = pattern.fullmatch(text)
        if match is None:
            raise ValueError(f"{text!r} is not the text of a positional reference.")
        return cls(
            tuple(
                int(level)
                for level in (match["levels"] or "").split(cls.LEVEL_SEPARATOR)
                if level
            ),
            int(match["paragraph"]) if match["paragraph"] else None,
            int(match["sentence"]) if match["sentence"] else None,
        )

    # --- The order

    def _key(self) -> tuple:
        """The structural order: a level before its sub-levels, the leaves of a
        level before its sub-levels, a paragraph before its sentences. It is the
        reading order when the leaves of a holder come before its sub-levels."""
        return (self.levels, self.paragraph or 0, self.sentence or 0)

    def __lt__(self, other: "PositionalReference") -> bool:
        if not isinstance(other, PositionalReference):
            return NotImplemented
        return self._key() < other._key()
