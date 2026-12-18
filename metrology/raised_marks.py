"""Lists the raised marks that a declaration by style would drop from a pdf.

An evaluation tool, outside the package: a book whose footnote references are set
in a size that other text shares declares its raised marks by style (see
GeometryDeclaration.raised_mark_minimum_offset), and the rule FootnoteMarkIsDropped
drops them. This tool applies such a declaration, given on the command line, to
the pdf, and prints as Markdown what the geometry layer makes of it:
- the marks: the fragments of the style, made of digits alone, that sit between
  the minimum and the maximum offset above a line, with the offsets seen and the
  first of them, each with the page and the text that precedes it on its line;
- the digits of the style that stay in the text (they sit at the level of a line,
  or higher than the maximum offset): the ones that the declaration leaves alone
  and that the steward looks at to be sure that they are no references.

It decides nothing: the steward asserts the numbers by looking at the pages.

Usage: see metrology/README.md.
"""

import argparse
import collections
import logging

from pypdf import PdfReader

from pdf_source import PdfSource
from pdf_to_markdown import (
    FragmentReader,
    GeometryBuilder,
    GeometryDeclaration,
    SpanRole,
)


class RaisedMarks:
    # The marks (and the digits left in the text) that the report shows, all of
    # them when the pages are chosen
    MAXIMUM_LISTED = 12
    # The characters of the line that precede a mark, as the report shows them
    CONTEXT_LENGTH = 30

    def __init__(
        self,
        label: str,
        path: str,
        reference_size: int,
        minimum_offset: int,
        maximum_offset: int,
        tolerance: int,
        every: int,
        pages: list[int] | None = None,
    ) -> None:
        self.label = label
        self.declaration = GeometryDeclaration(
            baseline_tolerance=tolerance,
            raised_mark_minimum_offset=minimum_offset,
            raised_mark_maximum_offset=maximum_offset,
            styles={
                GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset(
                    {(None, reference_size)}
                )
            },
        )
        self.pages_chosen = bool(pages)
        self.pages_read = 0
        # What the declaration makes of the pages: (page, offset, context, text)
        self.marks: list[tuple[int, int, str, str]] = []
        self.digits_left: list[tuple[int, int, str, str]] = []
        reader = PdfReader(path)
        fragment_reader = FragmentReader()
        builder = GeometryBuilder(self.declaration)
        for page_number in pages if pages else range(0, len(reader.pages), every):
            try:
                spans = fragment_reader.read(reader.pages[page_number])
            except NotImplementedError:
                continue
            self.pages_read += 1
            self._keep(page_number, builder.build(spans))

    def _keep(self, page_number: int, geometry) -> None:
        reference_style = GeometryDeclaration.FOOTNOTE_REFERENCE
        for line in geometry.lines:
            for index, span in enumerate(line.spans):
                if (
                    reference_style not in span.styles
                    or not span.text.strip().isdigit()
                ):
                    continue
                context = "".join(before.text for before in line.spans[:index])
                found = (
                    page_number,
                    span.baseline_in_points - line.baseline_in_points,
                    context[-self.CONTEXT_LENGTH :].replace("\n", " "),
                    span.text.strip(),
                )
                if span.role is SpanRole.RAISED_MARK:
                    self.marks.append(found)
                else:
                    self.digits_left.append(found)

    @staticmethod
    def _offsets(found: list[tuple[int, int, str, str]]) -> dict[int, int]:
        return dict(sorted(collections.Counter(item[1] for item in found).items()))

    def _examples(self, found: list[tuple[int, int, str, str]]) -> list[str]:
        step = 1 if self.pages_chosen else max(1, len(found) // self.MAXIMUM_LISTED)
        return [
            f"- page {page_number} (offset {offset}): ...{context!r} + {text!r}"
            for page_number, offset, context, text in found[::step][
                : None if self.pages_chosen else self.MAXIMUM_LISTED
            ]
        ] or ["None."]

    def report(self) -> str:
        declaration = self.declaration
        style_pairs = declaration.styles[GeometryDeclaration.FOOTNOTE_REFERENCE]
        lines = [
            f"## {self.label.replace('_', ' ')}",
            "",
            f"{self.pages_read} pages read. Page numbers are 0-based indexes. "
            f"Declaration: the style footnote_reference is {sorted(style_pairs)}, "
            f"minimum offset {declaration.raised_mark_minimum_offset}, maximum "
            f"offset {declaration.raised_mark_maximum_offset}, baseline tolerance "
            f"{declaration.baseline_tolerance}.",
            "",
            "### Marks that would be dropped",
            "",
            f"{len(self.marks)} marks, offsets in points {self._offsets(self.marks)}.",
            "",
        ]
        lines += self._examples(self.marks)
        lines += [
            "",
            "### Digits of the style that stay in the text",
            "",
            f"{len(self.digits_left)} digits, offsets in points "
            f"{self._offsets(self.digits_left)}. Look at them: a reference "
            f"among them means that the offsets of the declaration are wrong, a "
            f"page number or a list number means that they are right.",
            "",
        ]
        lines += self._examples(self.digits_left)
        return "\n".join(lines) + "\n"


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    PdfSource.add_arguments(parser)
    parser.add_argument(
        "--reference-size",
        type=int,
        required=True,
        metavar="TENTHS",
        help="the size of the footnote references, in tenths of a point "
        "(108 for 10.8 points)",
    )
    parser.add_argument(
        "--minimum-offset",
        type=int,
        required=True,
        metavar="POINTS",
        help="how far above the baseline of a line a mark sits at least " "(above 0)",
    )
    parser.add_argument(
        "--maximum-offset",
        type=int,
        required=True,
        metavar="POINTS",
        help="how far above the baseline of a line a mark sits at most",
    )
    parser.add_argument(
        "--tolerance", type=int, default=3, help="baseline tolerance in points"
    )
    parser.add_argument(
        "--pages",
        type=int,
        nargs="+",
        metavar="INDEX",
        help="read these pages only (0-based indexes), and list every mark and "
        "digit found on them",
    )
    parser.add_argument(
        "--every",
        type=int,
        default=1,
        help="read one page out of this many (default: all of them)",
    )
    return parser.parse_args()


def main():
    logging.disable(logging.CRITICAL)
    arguments = parse_arguments()
    print("# Raised marks by style\n")
    for source in arguments.sources:
        print(
            RaisedMarks(
                source.name,
                source.pdf_path,
                arguments.reference_size,
                arguments.minimum_offset,
                arguments.maximum_offset,
                arguments.tolerance,
                arguments.every,
                arguments.pages,
            ).report()
        )


if __name__ == "__main__":
    main()
