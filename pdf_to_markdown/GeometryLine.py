import re
from dataclasses import dataclass

from .Span import Span


@dataclass(frozen=True)
class GeometryLine:
    """The spans of one line of a page, from left to right.

    The baseline is that of the spans that build the line (the body text): the
    raised marks and the initials that were attached to it have their own.
    """

    WHITESPACE = re.compile(r"\s+")

    baseline_in_points: int
    spans: tuple[Span, ...]

    @property
    def text(self) -> str:
        return "".join(span.text for span in self.spans)

    @property
    def key(self) -> str:
        """The text of the line without any whitespace: two views of a page
        disagree about spaces, not about letters."""
        return self.WHITESPACE.sub("", self.text)

    @property
    def x_pt(self) -> float:
        return self.spans[0].x_pt
