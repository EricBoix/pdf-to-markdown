"""The geometry of pages written by hand, for the tests of the rules that read it."""

from pdf_to_markdown import (
    AlignedPage,
    GeometryBuilder,
    GeometryDeclaration,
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
