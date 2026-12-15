from dataclasses import dataclass
from enum import Enum


class PageFirstLineIndentationKind(Enum):
    """What the indentation of the first printed line of a page says."""

    # The first line is indented against the line below it, as the first line
    # of a paragraph is.
    FIRST_LINE_INDENT = "first_line_indent"
    # The first line is not indented against the line below it (a margin start,
    # a block indent, a hanging indent...): nothing to say.
    NOT_INDENTED = "not_indented"
    # The first line was not found, or has no line below it.
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PageFirstLineIndentation:
    """The indentation of the first printed line of a page, read from the x of
    the left end of its text, in points, against the line below it.

    The first line is indented when it starts at least as many points to the
    right of the line below it as the book declares (GeometryDeclaration.
    first_line_indent_in_points): a whole number, as the exact geometry asks
    (see docs/design_exact_geometry.md).
    """

    kind: PageFirstLineIndentationKind
    first_line_x_pt: float | None = None
    second_line_x_pt: float | None = None

    @classmethod
    def unknown(cls) -> "PageFirstLineIndentation":
        return cls(PageFirstLineIndentationKind.UNKNOWN)

    @classmethod
    def of_lines(
        cls,
        first_line_x_pt: float,
        second_line_x_pt: float,
        minimum_indent_in_points: int,
    ) -> "PageFirstLineIndentation":
        """The indentation of a first line against the line below it."""
        indented = first_line_x_pt - second_line_x_pt >= minimum_indent_in_points
        kind = (
            PageFirstLineIndentationKind.FIRST_LINE_INDENT
            if indented
            else PageFirstLineIndentationKind.NOT_INDENTED
        )
        return cls(kind, first_line_x_pt, second_line_x_pt)
