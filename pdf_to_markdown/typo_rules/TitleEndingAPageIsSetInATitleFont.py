from ..GeometryDeclaration import GeometryDeclaration
from ..Span import Span
from ..TitlePlaceholder import TitlePlaceholder
from .TypoRule import TypoRule


class TitleEndingAPageIsSetInATitleFont(TypoRule):
    """A line that ends a page is the title of a level when it is set in a font and
    a size that the book reserves for its titles.

    The pattern of the titles of a level of a book (its splitter, see
    StructuralInfoBase.level_splitters) needs blank lines after the title, and a
    centering that the layout text does not always give to a long title. A title
    that ends its page has no blank line, so the pattern does not see it and the
    merge of the pages glues it to the first sentence of the next page. The
    sources of the epigraphs, the attributions of the pull quotes and the titles
    of the pictures end pages too and look alike in the layout text: only their
    font or their size differs.

    The fonts are those of the style "title" that the book declares in its
    geometry (GeometryDeclaration.styles: base font name, without the prefix of a
    font subset, and size in tenths of a point, see FragmentSize): the geometry
    layer tags the spans of that style. The line must be the last text of the page
    and be read entirely from the last span, which is of that style.

    Action site: FontBlockMarker.mark_ending_title (called by LevelBreaker before
    the text is split into the levels that a title names), which replaces the
    line by its placeholder (TitlePlaceholder) that the splitter of the level
    reads. Trap: a rule that holds without any declared title style.
    """

    @staticmethod
    def is_set_in_a_title_font(span: Span) -> bool:
        return GeometryDeclaration.TITLE in span.styles

    def placeholder_for(self, title_line: str) -> str:
        """What stands in the text of the page for the title."""
        return TitlePlaceholder.make(title_line.strip())
