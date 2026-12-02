from ..HeadingPlaceholder import HeadingPlaceholder
from .TypoRule import TypoRule


class HeadingEndingAPageIsSetInAHeadingFont(TypoRule):
    """A line that ends a page is a heading when it is set in a font and a size
    that the book reserves for its headings.

    The pattern of the headings of a book (StructuralInfoBase, see
    ParagraphAndBlockquoteSplitter) needs blank lines after the title, and a
    centering that the layout text does not always give to a long title. A heading
    that ends its page has no blank line, so the pattern does not see it and the
    merge of the pages glues it to the first sentence of the next page. The
    sources of the epigraphs, the attributions of the pull quotes and the titles
    of the pictures end pages too and look alike in the layout text: only their
    font or their size differs.

    The fonts are those the book declares (StructuralInfoBase.heading_fonts: base
    font name and size, without the prefix of a font subset). The line must be
    the last text of the page and be read entirely from the last fragment, which
    is set in one of the fonts.

    Action site: FontBlockMarker.mark, which replaces the line by its placeholder
    (HeadingPlaceholder).
    Trap: a rule that holds without any declared heading font.
    """

    def __init__(self, heading_fonts: frozenset[tuple[str, int]] = frozenset()) -> None:
        self.heading_fonts = heading_fonts

    def is_set_in_a_heading_font(self, base_font_name: str, size: float) -> bool:
        return (base_font_name, round(size)) in self.heading_fonts

    def placeholder_for(self, heading_line: str) -> str:
        """What stands in the text of the page for the heading."""
        return HeadingPlaceholder.make(heading_line.strip())
