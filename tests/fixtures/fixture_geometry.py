"""The geometry of pages written by hand, for the tests of the rules that read it."""

from pdf_to_markdown import (
    AlignedPage,
    GeometryLine,
    PageGeometry,
    PageGeometryRegistry,
    Span,
)

LINE_SPACING = 14
BODY_SIZE_IN_TENTHS = 100


def geometry_registry_of(pages):
    """A registry from {page number: [(font name, text) or (font name, text, size
    in tenths), ...]}: each piece is a span on a line of its own, the first one
    on the top line of the page, so that the pieces are read in the order given."""
    registry = PageGeometryRegistry()
    for page_number, pieces in pages.items():
        lines = []
        for place, piece in enumerate(pieces):
            font_name, text, *size = piece
            baseline = 700 - LINE_SPACING * place
            span = Span(
                text, 56, baseline, size[0] if size else BODY_SIZE_IN_TENTHS, font_name
            )
            lines.append(GeometryLine(baseline, (span,)))
        registry.add(page_number, PageGeometry(tuple(lines)), AlignedPage(lines=()))
    return registry
