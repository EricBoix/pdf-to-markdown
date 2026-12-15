from ..AlignedPage import AlignedPage
from ..GeometryDeclaration import GeometryDeclaration
from ..Span import SpanRole
from .TypoRuleForGeometry import TypoRuleForGeometry


class IndentationIsCountedFromTheDeclaredOrigin(TypoRuleForGeometry):
    """The indentation of the lines of a page is counted from the left margin that
    the book declares, not from the leftmost text of the page.

    The layout text counts the leading whitespaces of a line from the leftmost text
    of its page: two lines at the same x are indented differently on two pages when
    the leftmost text of one of them is a table that starts further right. On a
    page for which the geometry of the book declares an origin
    (GeometryDeclaration.indentation_origin_in_points and
    indentation_space_in_points), the rule pads every line with the spaces that
    the distance between the leftmost text of the page and the origin makes, so
    that the regular expressions of the book, written against the indentation of
    the other pages, read this one alike. A page without a declared origin is left
    as it is.

    Action site: TextExtractor.extract_all.
    Trap: a rule that holds without any declared origin: nothing is padded.
    """

    def apply_to_page(
        self,
        page_text: str,
        aligned_page: AlignedPage,
        geometry_declaration: GeometryDeclaration,
    ) -> str:
        origin = geometry_declaration.indentation_origin_in_points
        if origin == 0:
            return page_text
        left_edges = [
            round(min(span.x_pt for span in body_spans))
            for line in aligned_page.lines
            if (
                body_spans := [
                    span for span in line.spans if span.role is SpanRole.BODY
                ]
            )
        ]
        if not left_edges:
            return page_text
        space = geometry_declaration.indentation_space_in_points
        # Whole numbers only: the distance in spaces, rounded to the nearest
        shift = (min(left_edges) - origin + space // 2) // space
        if shift <= 0:
            return page_text
        padding = " " * shift
        return "\n".join(
            padding + line if line.strip() else line for line in page_text.split("\n")
        )
