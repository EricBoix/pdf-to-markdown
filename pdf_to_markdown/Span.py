from dataclasses import dataclass
from enum import Enum

from .FontName import FontName


class SpanRole(Enum):
    """What the geometry layer made of a span, from the sizes that the book
    declares (see GeometryDeclaration). It gives no meaning to the span: a raised
    mark is not said to be a footnote reference, that is the business of a rule."""

    BODY = "body"
    RAISED_MARK = "raised mark"
    INITIAL = "initial"


@dataclass(frozen=True)
class Span:
    """A piece of text that the pypdf visitor handed over, with its place on the
    page.

    - x_pt: the x of its left end, in points from the left edge of the page, as
      the pdf gives it. It is kept as it is: it orders the spans of a line and is
      the position that annotates the line, no decision compares it.
    - baseline_in_points: the y of its baseline in points from the bottom of the
      page, rounded to the point (see FragmentReader).
    - size_in_tenths: the effective size in tenths of a point (see FragmentSize).
    - styles: the names of the styles that the book declares and that the span
      matches (GeometryDeclaration.styles: a (font, size) pair), set by the
      GeometryBuilder. A style says nothing of what the span is: a rule gives it a
      meaning.
    """

    text: str
    x_pt: float
    baseline_in_points: int
    size_in_tenths: int
    font_name: str | None = None
    role: SpanRole = SpanRole.BODY
    styles: frozenset[str] = frozenset()

    @property
    def base_font_name(self) -> str:
        return FontName.base(self.font_name)
