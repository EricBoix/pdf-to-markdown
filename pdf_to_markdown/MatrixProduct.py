from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class MatrixProduct:
    """The text matrix multiplied by the current matrix, as the pypdf visitor
    hands them over, written as the six terms of a pdf matrix (a, b, c, d, e, f).

    The position of a fragment on the page is its translation (e, f), in points
    from the bottom left corner of the page. The terms a and b tell whether the
    text is rotated, the term d is the vertical scale (see FragmentSize).
    """

    a: float
    b: float
    c: float
    d: float
    e: float
    f: float

    @classmethod
    def of(
        cls, text_matrix: Sequence[float], current_matrix: Sequence[float]
    ) -> "MatrixProduct":
        return cls(
            a=text_matrix[0] * current_matrix[0] + text_matrix[1] * current_matrix[2],
            b=text_matrix[0] * current_matrix[1] + text_matrix[1] * current_matrix[3],
            c=text_matrix[2] * current_matrix[0] + text_matrix[3] * current_matrix[2],
            d=text_matrix[2] * current_matrix[1] + text_matrix[3] * current_matrix[3],
            e=(
                text_matrix[4] * current_matrix[0]
                + text_matrix[5] * current_matrix[2]
                + current_matrix[4]
            ),
            f=(
                text_matrix[4] * current_matrix[1]
                + text_matrix[5] * current_matrix[3]
                + current_matrix[5]
            ),
        )

    @property
    def is_rotated(self) -> bool:
        """The text runs more up or down the page than along it."""
        return abs(self.a) < abs(self.b)
