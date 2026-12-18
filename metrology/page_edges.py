"""Reports what stands at the edges of the pages of a book, to decide its rules.

An evaluation tool, outside the package (like geometry_candidate.py): it reads the
pdf and prints, as Markdown, the evidence that the doc-steward needs to decide
whether a book declares the rules about the running headers, the page numbers, the
chapter openings and the origin of the indentation. It counts, it decides nothing.

For each PDF it prints:
- the lines that repeat at the top or at the bottom of the pages once their digits
  are masked (the running headers and footers: rule RunningHeaderIsRemovedByPattern
  reads a header at the top only, a footer is left to the sanitizer of the book);
- the lines made of digits alone at the edges, and the difference between the
  number printed and the 0-based index of the page (`convert_to_logical_page_number`
  of the structural information);
- the pages that hold little text (candidates for `drop_page`, or for the rule
  IllustrationRepeatingBodyIsDropped);
- the pages that hold rotated text (the title of an axis, a margin note): the
  chart and figure pages, which the converter reads badly. The converter drops
  the rotated text itself (see FragmentReader); the page is a candidate for
  `drop_page`, which the steward decides after looking at it;
- the pages whose first line (after the running header, if any) looks like the
  title of a chapter: no lowercase letter, short (the pattern of the chapter
  splitter of the book);
- the leftmost x of the text of each page in points (visitor view) against the
  leading whitespace of its leftmost layout line: the layout text counts its
  whitespace from the leftmost text of the page, so the same x gets two different
  indentations when that leftmost text moves (rule
  IndentationIsCountedFromTheDeclaredOrigin).

Usage: see metrology/README.md.
"""

import argparse
import collections
import logging
import re

from pypdf import PdfReader

from pdf_source import PdfSource
from pdf_to_markdown import FragmentReader, MatrixProduct


class PageEdges:
    # The non-empty lines looked at on each edge of a page
    EDGE_LINES = 2
    # A line is a header or a footer candidate when it repeats on that share of the
    # pages (the steward decides)
    MINIMUM_SHARE = 0.4
    # A page with fewer characters than that holds little text
    LITTLE_TEXT = 200
    # The characters of a line that the report shows
    LINE_START_LENGTH = 50
    # The pages that an entry lists
    MAXIMUM_LISTED_PAGES = 10
    DIGITS = re.compile(r"\d+")
    LONE_NUMBER = re.compile(r"^\s*(\d+)\s*$")
    CHAPTER_TITLE_SHAPE = re.compile(r"^[^a-z]{3,60}$")
    # The rotated pieces of text that an entry shows for a page
    MAXIMUM_ROTATED_TEXTS = 4

    def __init__(self, label: str, path: str) -> None:
        self.label = label
        self.layout_lines: dict[int, list[str]] = {}
        self.leftmost_x: dict[int, int] = {}
        # The text of the rotated fragments of the pages that hold some
        self.rotated_texts: dict[int, list[str]] = {}
        reader = PdfReader(path)
        fragment_reader = FragmentReader()
        for page_number, page in enumerate(reader.pages):
            try:
                text = page.extract_text(extraction_mode="layout")
                spans = fragment_reader.read(page)
                rotated_texts = self._rotated_texts(page)
            except NotImplementedError:
                continue
            if rotated_texts:
                self.rotated_texts[page_number] = rotated_texts
            self.layout_lines[page_number] = [
                line.rstrip() for line in text.split("\n") if line.strip()
            ]
            if spans:
                self.leftmost_x[page_number] = round(min(span.x_pt for span in spans))

    # ---- helpers --------------------------------------------------------

    @staticmethod
    def _rotated_texts(page) -> list[str]:
        """The text of the fragments that FragmentReader drops as rotated (or as
        standing left of the page)."""
        texts: list[str] = []

        def collect_fragment(text, cm_matrix, tm_matrix, font_dict, font_size):
            product = MatrixProduct.of(tm_matrix, cm_matrix)
            if text.strip() and (product.is_rotated or product.e < 0):
                texts.append(text.strip())

        page.extract_text(visitor_text=collect_fragment)
        return texts

    def _mask(self, line: str) -> str:
        return self.DIGITS.sub("#", " ".join(line.split()))

    def _pages_text(self, pages) -> str:
        shown = sorted(set(pages))[: self.MAXIMUM_LISTED_PAGES]
        more = len(set(pages)) - len(shown)
        return ", ".join(str(page) for page in shown) + (
            f" (and {more} more)" if more > 0 else ""
        )

    def _edges(self, page_number: int) -> tuple[list[str], list[str]]:
        lines = self.layout_lines[page_number]
        return lines[: self.EDGE_LINES], lines[-self.EDGE_LINES :]

    @staticmethod
    def _leading_whitespace(line: str) -> int:
        return len(line) - len(line.lstrip())

    # ---- sections -------------------------------------------------------

    def repeated_lines(self) -> list[str]:
        report = []
        for edge_name, edge_index in (("top", 0), ("bottom", 1)):
            seen: dict[str, set[int]] = collections.defaultdict(set)
            for page_number in self.layout_lines:
                for line in self._edges(page_number)[edge_index]:
                    seen[self._mask(line)].add(page_number)
            threshold = self.MINIMUM_SHARE * len(self.layout_lines)
            for masked, pages in sorted(seen.items(), key=lambda item: -len(item[1])):
                if len(pages) >= threshold:
                    report.append(
                        f"- {edge_name}: {masked[: self.LINE_START_LENGTH]!r} on "
                        f"{len(pages)} of {len(self.layout_lines)} pages"
                    )
        return report or ["None."]

    def page_numbers(self) -> list[str]:
        offsets: dict[int, list[int]] = collections.defaultdict(list)
        for page_number in self.layout_lines:
            for edge in self._edges(page_number):
                for line in edge:
                    match = self.LONE_NUMBER.match(line)
                    if match:
                        offsets[int(match.group(1)) - page_number].append(page_number)
        if not offsets:
            return ["None."]
        report = []
        for offset, pages in sorted(offsets.items(), key=lambda item: -len(item[1])):
            report.append(
                f"- printed number = page index + {offset}: {len(pages)} pages "
                f"({self._pages_text(pages)})"
            )
        without = [
            page_number
            for page_number in self.layout_lines
            if not any(
                self.LONE_NUMBER.match(line)
                for edge in self._edges(page_number)
                for line in edge
            )
        ]
        report.append(
            f"- pages with no such line: {self._pages_text(without) or 'none'}"
        )
        return report

    def little_text(self) -> list[str]:
        pages = {
            page_number: sum(len(line.strip()) for line in lines)
            for page_number, lines in self.layout_lines.items()
            if sum(len(line.strip()) for line in lines) < self.LITTLE_TEXT
        }
        return [
            (
                f"- page {page_number}: {size} characters, first line "
                f"{self.layout_lines[page_number][0].strip()[: self.LINE_START_LENGTH]!r}"
                if self.layout_lines[page_number]
                else f"- page {page_number}: blank"
            )
            for page_number, size in sorted(pages.items())
        ] or ["None."]

    def rotated_text(self) -> list[str]:
        pages = sorted(self.rotated_texts.items())
        report = [
            f"- page {page_number}: {len(texts)} rotated fragment(s): "
            f"{', '.join(repr(text) for text in texts[: self.MAXIMUM_ROTATED_TEXTS])}"
            for page_number, texts in pages[: self.MAXIMUM_LISTED_PAGES]
        ]
        if len(pages) > self.MAXIMUM_LISTED_PAGES:
            report.append(
                f"- ... and {len(pages) - self.MAXIMUM_LISTED_PAGES} more pages "
                f"({len(pages)} pages in all)"
            )
        return report or ["None."]

    def chapter_openings(self) -> list[str]:
        report = []
        for page_number, lines in sorted(self.layout_lines.items()):
            candidates = [
                line.strip()
                for line in lines[: self.EDGE_LINES]
                if self.CHAPTER_TITLE_SHAPE.match(line.strip())
                and not self.LONE_NUMBER.match(line)
            ]
            if candidates:
                report.append(
                    f"- page {page_number}: {candidates[0]!r}, centered at column "
                    f"{self._leading_whitespace(lines[0])}"
                )
        return report or ["None."]

    def origin(self) -> list[str]:
        by_x: dict[int, collections.Counter] = collections.defaultdict(
            collections.Counter
        )
        for page_number, x_pt in self.leftmost_x.items():
            lines = self.layout_lines[page_number]
            if lines:
                leftmost_indent = min(self._leading_whitespace(line) for line in lines)
                by_x[x_pt][leftmost_indent] += 1
        report = []
        for x_pt, indents in sorted(by_x.items()):
            report.append(
                f"- leftmost text at x = {x_pt} points: its layout line has "
                f"{dict(sorted(indents.items()))} leading whitespaces (indent: pages)"
            )
        pages_by_indent: dict[int, list[int]] = collections.defaultdict(list)
        for page_number, lines in self.layout_lines.items():
            if lines:
                pages_by_indent[
                    min(self._leading_whitespace(line) for line in lines)
                ].append(page_number)
        report.append("")
        for indent, pages in sorted(pages_by_indent.items()):
            report.append(
                f"- leftmost layout line has {indent} leading whitespaces on "
                f"{len(pages)} pages ({self._pages_text(pages)})"
            )
        return report or ["None."]

    def report(self) -> str:
        lines = [f"## {self.label.replace('_', ' ')}", ""]
        lines.append(
            f"{len(self.layout_lines)} pages read. Page numbers are 0-based indexes."
        )
        sections = (
            ("Lines that repeat at an edge (digits masked)", self.repeated_lines()),
            ("Page numbers at the edges", self.page_numbers()),
            ("Pages that hold little text", self.little_text()),
            ("Pages that hold rotated text", self.rotated_text()),
            ("Pages that open like a chapter", self.chapter_openings()),
            ("Origin of the indentation", self.origin()),
        )
        for title, entries in sections:
            lines += ["", f"### {title}", ""] + entries
        return "\n".join(lines) + "\n"


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    PdfSource.add_arguments(parser)
    return parser.parse_args()


def main():
    logging.disable(logging.CRITICAL)
    arguments = parse_arguments()
    print("# Page edges\n")
    for source in arguments.sources:
        print(PageEdges(source.name, source.pdf_path).report())


if __name__ == "__main__":
    main()
