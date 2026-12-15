from dataclasses import dataclass

from .AlignedLine import AlignedLine
from .GeometryLine import GeometryLine


@dataclass(frozen=True)
class AlignedPage:
    """The lines of the text of a page, each with its geometry when it has one.

    The text stays the text: a line without geometry is not an error, it is a line
    that keeps what it had before (the fallback is per line, not per page).
    """

    lines: tuple[AlignedLine, ...]
    unused_geometry_lines: tuple[GeometryLine, ...] = ()

    @property
    def lines_without_geometry(self) -> tuple[AlignedLine, ...]:
        return tuple(line for line in self.lines if not line.has_geometry)

    @property
    def is_aligned(self) -> bool:
        """Every line of the text has its geometry and every geometry line serves
        a line of the text."""
        return not self.lines_without_geometry and not self.unused_geometry_lines
