from dataclasses import dataclass

from .GeometryLine import GeometryLine
from .Span import Span


@dataclass(frozen=True)
class PageGeometry:
    """The lines of a page, from the top of the page to its bottom."""

    lines: tuple[GeometryLine, ...]

    @property
    def spans(self) -> tuple[Span, ...]:
        """The spans of the page in the order that it is read: the lines from the
        top of the page, the spans of a line from left to right."""
        return tuple(span for line in self.lines for span in line.spans)
