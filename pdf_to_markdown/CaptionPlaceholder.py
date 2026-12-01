import re


class CaptionPlaceholder:
    """The line standing for a caption within the text of a page.

    A caption (the legend of a picture, see the rule CaptionIsSetInACaptionFont)
    is cut out of the text of its page before the text is broken into chapters
    and paragraphs, so that it is never taken for running text: it would be
    merged with the paragraph above it, or counted as the beginning of a
    paragraph. The splitters turn the placeholder into a caption part (see
    Part and ParagraphAndBlockquoteSplitter).

    The text of the caption stays within the placeholder with its line breaks,
    so that whatever joins the lines of a paragraph (hyphens at the end of a
    line...) joins those of the caption just the same.
    """

    PATTERN = re.compile(
        r"^<<caption:(?P<caption_text>.*?)>>$", re.MULTILINE | re.DOTALL
    )

    @staticmethod
    def make(caption_text: str) -> str:
        return f"<<caption:{caption_text}>>"
