import re


class BoxPlaceholder:
    """The two lines that frame a box within the text of a page.

    A box (see the rule BoxIsATitledBlockInACaptionFont) stays part of the text:
    it is not cut out. Its lines keep their place, between a line that opens it
    and a line that closes it, so that the splitters break it into paragraphs
    the way they break any text, and mark each of them as a paragraph of a box
    (see Part and ParagraphAndBlockquoteSplitter).
    """

    BEGIN = "<<box>>"
    END = "<<end box>>"
    PATTERN = re.compile(
        r"^" + re.escape(BEGIN) + r"\n(?P<box_text>.*?)\n" + re.escape(END) + r"$",
        re.MULTILINE | re.DOTALL,
    )

    @classmethod
    def frame(cls, box_lines: list[str]) -> list[str]:
        return [cls.BEGIN, *box_lines, cls.END]
