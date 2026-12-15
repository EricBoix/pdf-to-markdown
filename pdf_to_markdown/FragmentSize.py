from typing import Sequence

from .MatrixProduct import MatrixProduct


class FragmentSize:
    """The size of a fragment of text, in the unit that the books declare.

    The size that the pypdf visitor reports is the size of the font operator,
    which the matrices scale: a book can set 1.0 for every fragment and put the
    whole size in the matrix (MCTB2, Collecting Gold Dust). The effective size is
    that size scaled by the matrices. It is read here, once, as a whole number of
    tenths of a point (28.6 points is 286): this is the only place where the
    decimal number is read, as docs/design_exact_geometry.md asks. Everything
    downstream compares whole numbers.
    """

    TENTHS_PER_POINT = 10

    @classmethod
    def in_tenths(
        cls,
        font_size: float,
        cm_matrix: Sequence[float],
        tm_matrix: Sequence[float],
    ) -> int:
        """The effective size of a fragment of the pypdf visitor, in tenths of a
        point: the font size times the vertical scale of the text matrix
        multiplied by the current matrix (the fourth term of their product, the
        same one that gives the y of the fragment)."""
        vertical_scale = MatrixProduct.of(tm_matrix, cm_matrix).d
        return round(abs(font_size * vertical_scale) * cls.TENTHS_PER_POINT)
