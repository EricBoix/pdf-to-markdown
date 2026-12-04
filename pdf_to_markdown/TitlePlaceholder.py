import re


class TitlePlaceholder:
    """The line standing for a title within the text of a page.

    A title that ends its page, set in a font of the titles (see the rule
    TitleEndingAPageIsSetInATitleFont), is replaced by this line when the text of
    the page is about to be split into the levels that it names: the pattern of
    the titles of a book needs blank lines after the title and a centering that
    the layout text does not always give. The splitter of the level that the
    title names reads the placeholder as the name of a sublevel (see
    LevelBreaker).
    """

    PATTERN = re.compile(r"^<<title:(?P<title_text>[^\n]*?)>>$", re.MULTILINE)

    @staticmethod
    def make(title_text: str) -> str:
        return f"<<title:{title_text}>>"
