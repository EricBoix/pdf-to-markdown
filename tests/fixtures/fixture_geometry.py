"""The geometry of pages written by hand, for the tests of the rules that read it."""

from pdf_to_markdown import (
    AlignedLine,
    AlignedPage,
    GeometryBuilder,
    GeometryDeclaration,
    GeometryLine,
    PageGeometry,
    PageGeometryRegistry,
    Span,
)

LINE_SPACING = 14
BODY_SIZE_IN_TENTHS = 100


def spans_of(pieces):
    """The spans of pieces (font name, text) or (font name, text, size in tenths),
    each on a line of its own, the first one on the top line, so that they are
    read in the order given."""
    spans = []
    for place, piece in enumerate(pieces):
        font_name, text, *size = piece
        spans.append(
            Span(
                text,
                56,
                700 - LINE_SPACING * place,
                size[0] if size else BODY_SIZE_IN_TENTHS,
                font_name,
            )
        )
    return spans


def geometry_registry_of(pages, declaration=None):
    """A registry from {page number: [piece, ...]} (see spans_of), the pieces
    grouped and tagged by the geometry layer from the declaration (the default
    one when none is given)."""
    builder = GeometryBuilder(declaration or GeometryDeclaration())
    registry = PageGeometryRegistry()
    for page_number, pieces in pages.items():
        registry.add(
            page_number, builder.build(spans_of(pieces)), AlignedPage(lines=())
        )
    return registry


LEFT_MARGIN_IN_POINTS = 72
POINTS_PER_SPACE = 4


def aligned_page_of_indented_lines(lines):
    """An aligned page from lines of text whose leading spaces stand for the
    indentation: a line starts POINTS_PER_SPACE points to the right of the left
    margin for each leading space (an empty line has no geometry)."""
    aligned_lines = []
    for line_index, line in enumerate(lines):
        if not line.strip():
            aligned_lines.append(AlignedLine(line_index, line))
            continue
        x_pt = LEFT_MARGIN_IN_POINTS + POINTS_PER_SPACE * (
            len(line) - len(line.lstrip())
        )
        span = Span(
            line.strip(), x_pt, 700 - LINE_SPACING * line_index, BODY_SIZE_IN_TENTHS
        )
        geometry_line = GeometryLine(span.baseline_in_points, (span,))
        aligned_lines.append(AlignedLine(line_index, line, (geometry_line,)))
    return AlignedPage(lines=tuple(aligned_lines))


def registry_of_indented_lines(page_number, lines):
    """A registry holding one page made of lines whose leading spaces stand for
    their indentation (see aligned_page_of_indented_lines)."""
    registry = PageGeometryRegistry()
    registry.add(page_number, PageGeometry(()), aligned_page_of_indented_lines(lines))
    return registry
