import re


class HeadingPlaceholder:
    """The line standing for a heading within the text of a page.

    A heading that ends its page, set in a font of the headings (see the rule
    HeadingEndingAPageIsSetInAHeadingFont), is replaced by this line when the text
    of the page is about to be split into paragraphs: the pattern of the headings
    of a book (see ParagraphAndBlockquoteSplitter) needs blank lines after the
    title and a centering that the layout text does not always give. The splitter
    turns the placeholder into a heading part (see Part).
    """

    PATTERN = re.compile(r"^<<heading:(?P<heading_text>[^\n]*?)>>$", re.MULTILINE)

    @staticmethod
    def make(heading_text: str) -> str:
        return f"<<heading:{heading_text}>>"
