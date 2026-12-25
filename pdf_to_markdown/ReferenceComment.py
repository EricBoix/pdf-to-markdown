import re

from .PositionalReference import PositionalReference


class ReferenceComment:
    """The html comment that tells the positional reference of what stands next to
    it in the annotated markdown, e.g.

        It is calm. <!-- ref 3.2:5.1 -->

    - a sentence is followed by its comment, glued to it by one space (the
      comment marks where the sentence ends);
    - a sub-chapter has its comment after its header line, glued to it;
    - a table has its comment on a line of its own, before it;
    - a paragraph has none: its first sentence tells it.

    The text of the reference is written and read by PositionalReference only,
    as the page marker is by PageMarker. This class only puts it in a comment,
    and reads it back (the splitters and the docs server import it).
    """

    PATTERN = re.compile(r"<!-- ref (?P<reference>[0-9.:]+) -->")

    @staticmethod
    def of(reference: PositionalReference) -> str:
        return f"<!-- ref {reference.text} -->"

    @classmethod
    def parse(cls, text: str) -> PositionalReference | None:
        """The reference that a comment tells, None when it is not a reference
        comment (nor the text of a reference, see PositionalReference.parse)."""
        match = cls.PATTERN.fullmatch(text.strip())
        if not match:
            return None
        try:
            return PositionalReference.parse(match.group("reference"))
        except ValueError:
            return None
