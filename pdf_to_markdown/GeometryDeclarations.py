from typing import Mapping

from .Errors import ConverterError
from .GeometryDeclaration import GeometryDeclaration


class GeometryDeclarations:
    """The geometry declaration of every page of a book: the default of the book,
    and the overrides of the pages or the ranges of pages that name the fields
    they change (the others are inherited from the default).

    An override is keyed by a page number or by a range of page numbers (step 1,
    e.g. range(300, 400)). Two overrides may not cover the same page: which one
    would win is not a question that the declaration answers by order.
    """

    def __init__(
        self,
        default: GeometryDeclaration,
        overrides: Mapping[int | range, Mapping[str, object]],
    ) -> None:
        if not isinstance(default, GeometryDeclaration):
            raise ConverterError(
                f"The geometry of a book is a GeometryDeclaration, not {default!r}."
            )
        self.default = default
        self._overridden: list[tuple[range, GeometryDeclaration]] = []
        for key, changed_fields in overrides.items():
            pages = self._pages_of(key)
            for other_pages, _ in self._overridden:
                if pages.start < other_pages.stop and other_pages.start < pages.stop:
                    raise ConverterError(
                        f"The geometry overrides {pages} and {other_pages} cover "
                        f"the same page(s)."
                    )
            self._overridden.append((pages, default.overridden_by(changed_fields)))

    @staticmethod
    def _pages_of(key: object) -> range:
        if type(key) is int and key >= 0:
            return range(key, key + 1)
        if isinstance(key, range) and key.step == 1 and 0 <= key.start < key.stop:
            return key
        raise ConverterError(
            f"A geometry override is keyed by a page number or by a range of page "
            f"numbers (step 1, not empty), not {key!r}."
        )

    def declares_style(self, style_name: str) -> bool:
        """Whether the book, or one of its pages, declares the style."""
        return any(
            style_name in declaration.styles and declaration.styles[style_name]
            for declaration in self._every_declaration()
        )

    def declares_raised_marks(self) -> bool:
        """Whether the book, or one of its pages, declares its raised marks, by
        a size or by the style of the footnote references."""
        return any(
            declaration.raised_mark_sizes_in_tenths
            or declaration.raised_marks_are_of_a_style
            for declaration in self._every_declaration()
        )

    def declares_first_line_indent(self) -> bool:
        """Whether the book, or one of its pages, declares how far a first line
        sticks out to be indented."""
        return any(
            declaration.first_line_indent_in_points
            for declaration in self._every_declaration()
        )

    def declares_indentation_origin(self) -> bool:
        """Whether the book, or one of its pages, declares where the left margin
        of the text is."""
        return any(
            declaration.indentation_origin_in_points
            for declaration in self._every_declaration()
        )

    def _every_declaration(self) -> list[GeometryDeclaration]:
        return [self.default] + [declaration for _, declaration in self._overridden]

    def for_page(self, page_number: int) -> GeometryDeclaration:
        for pages, declaration in self._overridden:
            if page_number in pages:
                return declaration
        return self.default
