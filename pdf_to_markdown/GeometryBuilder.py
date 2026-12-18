from dataclasses import dataclass, field, replace
from typing import Iterable

from .GeometryDeclaration import GeometryDeclaration
from .GeometryLine import GeometryLine
from .PageGeometry import PageGeometry
from .Span import Span, SpanRole


@dataclass
class _LineUnderConstruction:
    baseline_in_points: int
    spans: list[Span] = field(default_factory=list)


class GeometryBuilder:
    """Groups the spans of a page into lines, from the whole numbers that the book
    declares (see GeometryDeclaration and docs/design_exact_geometry.md).

    Two steps. The spans whose size is neither a raised mark size nor an initial
    size are the body: they build the lines, a span joining the line above it
    when its baseline is within the baseline tolerance of the baseline of the
    line (that of its first span). Then each raised mark and each initial is
    attached to a line, and flagged: a raised mark to the nearest line below it
    within the maximum offset, an initial to the nearest line within the baseline
    tolerance. One that no line takes stands on a line of its own, flagged too.

    A book may declare its raised marks by style (see
    GeometryDeclaration.raised_mark_minimum_offset) when their size is shared by
    other text: a raised mark is then a span of the style FOOTNOTE_REFERENCE made
    of digits alone, which does not build a line either, and which a line takes
    only when it sits between the minimum and the maximum offset above it. One
    that no line takes so is no mark: it is attached to the line within the
    baseline tolerance, or stands on a line of its own, in the body.

    Every decision compares whole numbers. The spans are not changed but for
    their role.
    """

    def __init__(self, declaration: GeometryDeclaration) -> None:
        self.declaration = declaration

    def build(self, spans: Iterable[Span]) -> PageGeometry:
        spans = [self._with_styles(span) for span in spans]
        initial_sizes = self.declaration.initial_sizes_in_tenths
        body = [
            span
            for span in spans
            if span.size_in_tenths not in initial_sizes
            and not self._may_be_a_raised_mark(span)
        ]
        lines = self._lines_of_the_body(body)
        lines_of_their_own: list[_LineUnderConstruction] = []
        for span in spans:
            if self._may_be_a_raised_mark(span):
                role = SpanRole.RAISED_MARK
            elif span.size_in_tenths in initial_sizes:
                role = SpanRole.INITIAL
            else:
                continue
            flagged = replace(span, role=role)
            line = self._line_taking(flagged, lines)
            if line is None and self.declaration.raised_marks_are_of_a_style:
                # Digits of the style that no line takes as a mark: body text,
                # which may join the lines that other such digits stand on
                flagged = replace(span, role=SpanRole.BODY)
                line = self._line_taking(flagged, lines + lines_of_their_own)
            if line is not None:
                line.spans.append(flagged)
            else:
                lines_of_their_own.append(
                    _LineUnderConstruction(span.baseline_in_points, [flagged])
                )
        lines += lines_of_their_own
        lines.sort(key=lambda line: -line.baseline_in_points)
        return PageGeometry(
            tuple(
                geometry_line
                for geometry_line in (self._frozen(line) for line in lines)
                if geometry_line.key
            )
        )

    def _may_be_a_raised_mark(self, span: Span) -> bool:
        """Whether the span may be a raised mark: it has a size of the raised
        marks or, for a book that declares them by style, it is made of digits
        alone and has the style of the footnote references (a line decides
        whether it sits raised)."""
        if span.size_in_tenths in self.declaration.raised_mark_sizes_in_tenths:
            return True
        return (
            self.declaration.raised_marks_are_of_a_style
            and GeometryDeclaration.FOOTNOTE_REFERENCE in span.styles
            and span.text.strip().isdigit()
        )

    def _with_styles(self, span: Span) -> Span:
        """The span tagged with the styles of the book that it matches."""
        styles = self.declaration.styles_of(span.base_font_name, span.size_in_tenths)
        return replace(span, styles=styles) if styles else span

    def _lines_of_the_body(self, body: list[Span]) -> list[_LineUnderConstruction]:
        lines: list[_LineUnderConstruction] = []
        for span in sorted(
            body, key=lambda span: (-span.baseline_in_points, span.x_pt)
        ):
            if (
                lines
                and abs(span.baseline_in_points - lines[-1].baseline_in_points)
                <= self.declaration.baseline_tolerance
            ):
                lines[-1].spans.append(span)
            else:
                lines.append(_LineUnderConstruction(span.baseline_in_points, [span]))
        return lines

    def _line_taking(
        self, flagged: Span, lines: list[_LineUnderConstruction]
    ) -> _LineUnderConstruction | None:
        """The nearest line that the span may be attached to, the first one from
        the top of the page when two are as near."""
        nearest: _LineUnderConstruction | None = None
        nearest_distance = 0
        for line in lines:
            offset = flagged.baseline_in_points - line.baseline_in_points
            if flagged.role is SpanRole.RAISED_MARK:
                may_be_attached = (
                    self.declaration.raised_mark_minimum_offset
                    <= offset
                    <= self.declaration.raised_mark_maximum_offset
                )
            else:
                may_be_attached = abs(offset) <= self.declaration.baseline_tolerance
            if may_be_attached and (nearest is None or abs(offset) < nearest_distance):
                nearest = line
                nearest_distance = abs(offset)
        return nearest

    @staticmethod
    def _frozen(line: _LineUnderConstruction) -> GeometryLine:
        return GeometryLine(
            line.baseline_in_points,
            tuple(sorted(line.spans, key=lambda span: span.x_pt)),
        )
