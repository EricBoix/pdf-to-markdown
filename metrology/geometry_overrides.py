"""Lists what a book declares for its geometry: the book level and the overrides.

An evaluation tool, outside the package: it reads the converter of a book (its
StructuralInfo) and prints, as Markdown, the geometry that the book declares
(GeometryDeclaration, the fields that differ from the defaults), the overrides
of the book (`geometry_overrides`, per page or per range of pages) and the
overrides that its pages declare in `pages_info` (`geometry_override`). It tells
which books depend on a geometry of their own on some pages, and for which
values, to judge whether a per-page declaration is a workaround to retire or a
need of the layout.

It reads no pdf. Usage: see metrology/README.md.
"""

import argparse
import dataclasses

from book_under_measure import BookUnderMeasure
from pdf_source import PdfSource
from pdf_to_markdown import GeometryDeclaration


class GeometryOverrides:
    def __init__(self, book: BookUnderMeasure) -> None:
        self.book = book
        self.structural_info = book.structural_info

    @staticmethod
    def _place(key: int | range) -> str:
        if isinstance(key, range):
            return f"pages {key.start} to {key.stop - 1}"
        return f"page {key}"

    @staticmethod
    def _fields_set(declaration: GeometryDeclaration) -> dict[str, object]:
        """The fields of a declaration that differ from the defaults."""
        defaults = GeometryDeclaration()
        return {
            field.name: getattr(declaration, field.name)
            for field in dataclasses.fields(declaration)
            if getattr(declaration, field.name) != getattr(defaults, field.name)
        }

    def report(self) -> str:
        info = self.structural_info
        lines = [f"## {self.book.name.replace('_', ' ')}", ""]
        lines.append("### Geometry of the book (fields that differ from the defaults)")
        lines.append("")
        fields_set = self._fields_set(info.geometry)
        lines.extend(
            [f"- `{name}`: {value!r}" for name, value in fields_set.items()]
            or ["None: the defaults."]
        )
        lines += ["", "### Overrides of the book (`geometry_overrides`)", ""]
        lines.extend(
            [
                f"- {self._place(key)}: {dict(override)!r}"
                for key, override in info.geometry_overrides.items()
            ]
            or ["None."]
        )
        lines += ["", "### Overrides of the pages (`pages_info`)", ""]
        page_overrides = [
            (page_number, info.page_info(page_number).geometry_override)
            for page_number in sorted(info.pages_info)
            if info.page_info(page_number).geometry_override is not None
        ]
        lines.extend(
            [
                f"- page {page_number}: {dict(override)!r}"
                for page_number, override in page_overrides
            ]
            or ["None."]
        )
        return "\n".join(lines) + "\n"


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "book_repository",
        type=PdfSource.of_repository,
        help="the clone of a book repository (jejune_doc_...): the converter of "
        "the book is read",
    )
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    print(GeometryOverrides(BookUnderMeasure(arguments.book_repository)).report())


if __name__ == "__main__":
    main()
