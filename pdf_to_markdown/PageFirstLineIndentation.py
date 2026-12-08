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
    """The indentation of the first printed line of a page, counted in
    whitespaces (characters) of the layout text of the page.

    The leading whitespaces of a line of the layout text are relative to the
    leftmost text of the page: only two lines of the same page are compared
    (see PageTopLinesRegistry).
    """

    # How many whitespaces more than the line below it the first line must have
    # to be a first-line indent (the indent of a paragraph is about 3)
    MINIMUM_INDENT_CHARACTERS = 2

    kind: PageFirstLineIndentationKind
    first_line_spaces: int | None = None
    second_line_spaces: int | None = None

    @classmethod
    def unknown(cls) -> "PageFirstLineIndentation":
        return cls(PageFirstLineIndentationKind.UNKNOWN)

    @classmethod
    def of_lines(
        cls, first_line_spaces: int, second_line_spaces: int
    ) -> "PageFirstLineIndentation":
        """The indentation of a first line against the line below it."""
        indented = (
            first_line_spaces - second_line_spaces >= cls.MINIMUM_INDENT_CHARACTERS
        )
        kind = (
            PageFirstLineIndentationKind.FIRST_LINE_INDENT
            if indented
            else PageFirstLineIndentationKind.NOT_INDENTED
        )
        return cls(kind, first_line_spaces, second_line_spaces)
