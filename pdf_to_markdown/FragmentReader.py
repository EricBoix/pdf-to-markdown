from typing import Callable

from .FragmentSize import FragmentSize
from .MatrixProduct import MatrixProduct
from .Span import Span


class FragmentReader:
    """Reads the fragments that the pypdf visitor hands over for a page as spans.

    The matrices give the place and the size of a fragment. The reader drops the
    fragments that no line is made of: those without text (but for those that
    hold a space, plain or non-breaking, see FragmentSpaceIsKept), those outside
    the page (the pages of some producers hold a few at a negative x) and the
    rotated ones
    (layout mode strips the rotated text too, so the layout lines do not hold
    it). The baseline is rounded to the point and the size is read in tenths of a
    point (see FragmentSize): these are the only places where a decimal number is
    read, as docs/design_exact_geometry.md asks.

    The text of a span is the text of the fragment, or what the fold makes of it:
    a conversion folds the text of its pages to ASCII, and a line of that text is
    the same line as a geometry line only when both are folded the same way.
    """

    SPACES = (" ", "\xa0")

    def __init__(self, fold: Callable[[str], str] | None = None) -> None:
        self._fold = fold
        # The text of the rotated fragments of the page read last (and of those
        # that stand left of the page): the text that is dropped, so that the
        # converter can tell it
        self.rotated_texts: list[str] = []

    def _is_a_space(self, text: str) -> bool:
        return "\n" not in text and any(space in text for space in self.SPACES)

    def read(self, page) -> list[Span]:
        """The spans of the page, in the order of the visitor. pypdf raises
        NotImplementedError for a page that it cannot read: it is left to the
        caller."""
        spans: list[Span] = []
        self.rotated_texts = []

        def collect_fragment(text, cm_matrix, tm_matrix, font_dict, font_size):
            # A fragment that holds only a space (plain or non-breaking) is kept:
            # it is the space that the rule FragmentSpaceIsKept puts back in the
            # text. One that holds a line break is not: it is no space of a line.
            if not text.strip() and not self._is_a_space(text):
                return
            product = MatrixProduct.of(tm_matrix, cm_matrix)
            if product.is_rotated or product.e < 0:
                self.rotated_texts.append(
                    (text if self._fold is None else self._fold(text)).strip()
                )
                return
            spans.append(
                Span(
                    text=text if self._fold is None else self._fold(text),
                    x_pt=product.e,
                    baseline_in_points=round(product.f),
                    size_in_tenths=FragmentSize.in_tenths(
                        font_size, cm_matrix, tm_matrix
                    ),
                    font_name=str(font_dict.get("/BaseFont")) if font_dict else None,
                )
            )

        page.extract_text(visitor_text=collect_fragment)
        return spans
