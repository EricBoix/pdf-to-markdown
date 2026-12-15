from dataclasses import dataclass

from .GeometryLine import GeometryLine
from .Span import Span


@dataclass(frozen=True)
class AlignedLine:
    """A line of the text of a page, with the geometry lines that it matched.

    - line_index: the place of the line in the text of the page, split on its
      newlines (the empty lines count), so that the text can be annotated where
      it stands.
    - geometry_lines: the geometry line of the line, or the two or three geometry
      lines that the line was cut into (a heading set on another baseline than the
      text that follows it). Empty when the line has no geometry: the line is then
      left to its text alone (the fallback), as every line was before.
    - text: the text of the line as it was when the geometry was aligned with it.
      The rules of the kind TypoRuleForGeometry rewrite the text of the page after
      that (FootnoteMarkIsDropped drops the marks, IndentationIsCountedFromThe
      DeclaredOrigin pads the lines): this text is then no longer the one that the
      page keeps, and what reads it (the letters of a tail in
      FirstLineIndentationReader) must not count on its digits or its indentation.
    """

    line_index: int
    text: str
    geometry_lines: tuple[GeometryLine, ...] = ()

    @property
    def has_geometry(self) -> bool:
        return bool(self.geometry_lines)

    @property
    def spans(self) -> tuple[Span, ...]:
        """The spans of the line, from left to right."""
        return tuple(
            sorted(
                (span for line in self.geometry_lines for span in line.spans),
                key=lambda span: span.x_pt,
            )
        )
