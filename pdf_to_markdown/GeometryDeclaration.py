from dataclasses import dataclass, fields, replace
from typing import Mapping

from .Errors import ConverterError


@dataclass(frozen=True)
class GeometryDeclaration:
    """The whole numbers that a book declares for the geometry layer: what the
    grouping of the fragments of a page into lines compares with.

    The geometry is exact (see docs/design_exact_geometry.md): the conversion
    compares whole numbers that the doc-steward asserted by looking at the pdf,
    never a decimal threshold computed from the page. This is why a value that
    is not a whole number is refused here, at the declaration.

    - baseline_tolerance: in points, two fragments are on one line when their
      baselines, rounded to the point, differ by at most that much.
    - raised_mark_sizes_in_tenths: the sizes of the raised marks (the digit of a
      footnote reference, a symbol such as "*"), as the effective size (scaled
      by the matrices) in tenths of a point: 58 is a mark of 5.8 points. A
      fragment of such a size does not build a line, it is attached to one.
    - raised_mark_maximum_offset: in points, the farthest above the baseline of a
      line that a raised mark may sit and still belong to it. A book that
      declares raised marks declares it (it is 3.3 points on MCTB2, 4.5 on Zen).
    - initial_sizes_in_tenths: the sizes of the initials (a drop cap, an
      illumination), in tenths of a point: 286 is an initial of 28.6 points.
      An initial is attached to the line whose baseline is within the baseline
      tolerance of its own.
    """

    baseline_tolerance: int = 3
    raised_mark_sizes_in_tenths: frozenset[int] = frozenset()
    raised_mark_maximum_offset: int = 0
    initial_sizes_in_tenths: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        self._check_whole_number("baseline_tolerance", self.baseline_tolerance, 0)
        self._check_whole_number(
            "raised_mark_maximum_offset", self.raised_mark_maximum_offset, 0
        )
        self._check_sizes(
            "raised_mark_sizes_in_tenths", self.raised_mark_sizes_in_tenths
        )
        self._check_sizes("initial_sizes_in_tenths", self.initial_sizes_in_tenths)
        if self.raised_mark_sizes_in_tenths and self.raised_mark_maximum_offset == 0:
            raise ConverterError(
                "GeometryDeclaration: a book that declares raised_mark_sizes_in_tenths "
                "declares a raised_mark_maximum_offset above 0."
            )
        shared_sizes = self.raised_mark_sizes_in_tenths & self.initial_sizes_in_tenths
        if shared_sizes:
            raise ConverterError(
                f"GeometryDeclaration: the sizes {sorted(shared_sizes)} are declared "
                f"both as raised marks and as initials."
            )

    @staticmethod
    def _check_whole_number(name: str, value: object, minimum: int) -> None:
        # type() and not isinstance(): a bool is no number of points
        if type(value) is not int:
            raise ConverterError(
                f"GeometryDeclaration: {name} is a whole number, not {value!r} "
                f"(see docs/design_exact_geometry.md)."
            )
        if value < minimum:
            raise ConverterError(
                f"GeometryDeclaration: {name} is at least {minimum}, not {value}."
            )

    @classmethod
    def _check_sizes(cls, name: str, sizes: object) -> None:
        if not isinstance(sizes, frozenset):
            raise ConverterError(
                f"GeometryDeclaration: {name} is a frozenset of whole numbers, "
                f"not {sizes!r}."
            )
        for size in sizes:
            cls._check_whole_number(name, size, 1)

    @classmethod
    def field_names(cls) -> frozenset[str]:
        return frozenset(field.name for field in fields(cls))

    def overridden_by(self, overrides: Mapping[str, object]) -> "GeometryDeclaration":
        """This declaration, with the fields that the overrides name changed and
        the others inherited. The result is checked as a whole: an override of
        the raised mark sizes needs a maximum offset, its own or the inherited
        one."""
        unknown_names = set(overrides) - self.field_names()
        if unknown_names:
            raise ConverterError(
                f"GeometryDeclaration: unknown field(s) {sorted(unknown_names)}, "
                f"known fields are {sorted(self.field_names())}."
            )
        return replace(self, **overrides)
