import re


class ConverterNote:
    """The html comment that tells what the converter did, written where it did
    it, e.g.

        <!-- Converter note: footnote 3 dropped -->
        <!-- Converter note: page dropped, page reader=iv pdf=4 -->

    It is the one place where such a comment is written: whatever the converter
    drops, repairs or fails on (a page, a blockquote, a footnote mark, an item of
    a list), its note reads the same way, so that the human or the tool reading
    the markdown finds them all with one pattern.

    The note is only a text: the places that write it decide when (the annotated
    profile writes them, see OutputProfile) and where it stands (in place of a page
    marker, between two elements, within a sentence).
    """

    LABEL = "Converter note"

    _MORE_THAN_A_DASH = re.compile(r"--+")

    @classmethod
    def comment(cls, what: str, place: str | None = None) -> str:
        """The comment of a note telling what the converter did, and where when
        the note is about a page (the place of PageMarker.place, e.g.
        "page reader=iv pdf=4")."""
        told = what if place is None else f"{what}, {place}"
        return f"<!-- {cls.LABEL}: {told} -->"

    @classmethod
    def quoted(cls, text: str) -> str:
        """A text of the document, quoted to stand in a note: on one line, and
        with no two dashes in a row (they would close the comment)."""
        one_line = " ".join(text.split())
        return (
            "'"
            + cls._MORE_THAN_A_DASH.sub(lambda dashes: " ".join(dashes[0]), one_line)
            + "'"
        )
