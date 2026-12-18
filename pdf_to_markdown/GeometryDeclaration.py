from dataclasses import dataclass, field, fields, replace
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
    - raised_mark_minimum_offset: in points, how far above the baseline of a
      line a raised mark must sit at least. 0 (the default) declares the raised
      marks by their size (raised_mark_sizes_in_tenths). Above 0 declares them by
      the style FOOTNOTE_REFERENCE instead, for a book whose references are set
      in a size that other text shares (The Mind Illuminated: 10.8 points, also
      the size of the sidebars, which a size would take for marks): a raised mark
      is then a fragment of that style, made of digits alone, that sits between
      the minimum and the maximum offset above a line. A fragment of the style
      that is not so (digits at the level of the line, a word) stays in the
      text, in its line. It is declared with the style and a maximum offset, and
      without raised mark sizes.
    - initial_sizes_in_tenths: the sizes of the initials (a drop cap, an
      illumination), in tenths of a point: 286 is an initial of 28.6 points.
      An initial is attached to the line whose baseline is within the baseline
      tolerance of its own.
    - first_line_indent_in_points: in points, how far to the right of the line
      below it the first line of a page must start to be indented, as the first
      line of a paragraph is (the rule IndentedTailStartsParagraph). 0 declares
      none: the rule then knows nothing of the indentation of a page.
    - indentation_origin_in_points: in points, where the left margin of the text
      is (72 for a margin of an inch). The layout text counts the indentation of
      a line from the leftmost text of its page, so that a line at the same x is
      indented by one space on a page whose leftmost text is a table and by three
      on a page whose leftmost text is the body. A book that declares an origin
      for a page, and holds the rule IndentationIsCountedFromTheDeclaredOrigin,
      has the indentation of that page counted from the origin instead. 0 declares
      none.
    - indentation_space_in_points: in points, the width of the space with which
      the layout text pads the indentation of the body text (6 for 17.3 points
      read as 3 spaces); declared together with an origin.
    - styles: the named styles of the book, each a set of (base font name, size in
      tenths) pairs; a font of None stands for any font, a size of None for any
      size (a pair names at least one of the two). The geometry layer tags each
      span with the names of the styles that it matches and gives no meaning to
      the tag: the rules do (TITLE is read by the rule
      TitleEndingAPageIsSetInATitleFont, FOOTNOTE_REFERENCE by the rule
      FootnoteReferenceIsSetInASmallerSize, CAPTION by the rules
      CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont). The styles
      that a book gives other names are read by the declarations that name them
      (the lead words of a list, see ImplicitListFontBasedDeclaration). A style
      does not change the grouping of the spans into lines, but for the style
      FOOTNOTE_REFERENCE of a book that declares a raised_mark_minimum_offset.
    """

    # The names of the styles that the rules of the package read
    TITLE = "title"
    FOOTNOTE_REFERENCE = "footnote_reference"
    CAPTION = "caption"

    baseline_tolerance: int = 3
    raised_mark_sizes_in_tenths: frozenset[int] = frozenset()
    raised_mark_maximum_offset: int = 0
    raised_mark_minimum_offset: int = 0
    initial_sizes_in_tenths: frozenset[int] = frozenset()
    first_line_indent_in_points: int = 0
    indentation_origin_in_points: int = 0
    indentation_space_in_points: int = 0
    styles: Mapping[str, frozenset[tuple[str | None, int | None]]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        self._check_whole_number("baseline_tolerance", self.baseline_tolerance, 0)
        self._check_whole_number(
            "raised_mark_maximum_offset", self.raised_mark_maximum_offset, 0
        )
        self._check_whole_number(
            "raised_mark_minimum_offset", self.raised_mark_minimum_offset, 0
        )
        self._check_sizes(
            "raised_mark_sizes_in_tenths", self.raised_mark_sizes_in_tenths
        )
        self._check_sizes("initial_sizes_in_tenths", self.initial_sizes_in_tenths)
        self._check_whole_number(
            "first_line_indent_in_points", self.first_line_indent_in_points, 0
        )
        self._check_whole_number(
            "indentation_origin_in_points", self.indentation_origin_in_points, 0
        )
        self._check_whole_number(
            "indentation_space_in_points", self.indentation_space_in_points, 0
        )
        if self.indentation_origin_in_points and not self.indentation_space_in_points:
            raise ConverterError(
                "GeometryDeclaration: a book that declares an "
                "indentation_origin_in_points declares an indentation_space_in_points "
                "above 0."
            )
        self._check_styles(self.styles)
        if self.raised_mark_sizes_in_tenths and self.raised_mark_maximum_offset == 0:
            raise ConverterError(
                "GeometryDeclaration: a book that declares raised_mark_sizes_in_tenths "
                "declares a raised_mark_maximum_offset above 0."
            )
        if self.raised_marks_are_of_a_style:
            if self.raised_mark_sizes_in_tenths:
                raise ConverterError(
                    "GeometryDeclaration: the raised marks are declared both by "
                    "size (raised_mark_sizes_in_tenths) and by style "
                    "(raised_mark_minimum_offset above 0): by one only."
                )
            if not self.styles.get(self.FOOTNOTE_REFERENCE):
                raise ConverterError(
                    f"GeometryDeclaration: a book that declares a "
                    f"raised_mark_minimum_offset declares the style "
                    f"{self.FOOTNOTE_REFERENCE!r}, which names its raised marks."
                )
            if self.raised_mark_maximum_offset < self.raised_mark_minimum_offset:
                raise ConverterError(
                    f"GeometryDeclaration: the raised_mark_maximum_offset "
                    f"({self.raised_mark_maximum_offset}) is not below the "
                    f"raised_mark_minimum_offset ({self.raised_mark_minimum_offset})."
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
    def _check_styles(cls, styles: object) -> None:
        if not isinstance(styles, Mapping):
            raise ConverterError(
                f"GeometryDeclaration: styles is a mapping from the name of a style "
                f"to a frozenset of (font, size in tenths) pairs, not {styles!r}."
            )
        for style_name, pairs in styles.items():
            if not isinstance(style_name, str) or not style_name:
                raise ConverterError(
                    f"GeometryDeclaration: the name of a style is a non empty "
                    f"string, not {style_name!r}."
                )
            if not isinstance(pairs, frozenset):
                raise ConverterError(
                    f"GeometryDeclaration: the style {style_name!r} is a frozenset "
                    f"of (font, size in tenths) pairs, not {pairs!r}."
                )
            for pair in pairs:
                if not (
                    isinstance(pair, tuple)
                    and len(pair) == 2
                    and (pair[0] is None or isinstance(pair[0], str))
                    and (pair[0] is not None or pair[1] is not None)
                ):
                    raise ConverterError(
                        f"GeometryDeclaration: a pair of the style {style_name!r} "
                        f"is (base font name or None, size in tenths or None), "
                        f"naming at least one of the two, not {pair!r}."
                    )
                if pair[1] is not None:
                    cls._check_whole_number(
                        f"the size of the style {style_name!r}", pair[1], 1
                    )

    @property
    def raised_marks_are_of_a_style(self) -> bool:
        """Whether the raised marks are the fragments of the style
        FOOTNOTE_REFERENCE (see raised_mark_minimum_offset) and not those of a
        size."""
        return self.raised_mark_minimum_offset > 0

    def styles_of(self, base_font_name: str, size_in_tenths: int) -> frozenset[str]:
        """The names of the styles that a font and a size match."""
        return frozenset(
            style_name
            for style_name, pairs in self.styles.items()
            if (base_font_name, size_in_tenths) in pairs
            or (None, size_in_tenths) in pairs
            or (base_font_name, None) in pairs
        )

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
