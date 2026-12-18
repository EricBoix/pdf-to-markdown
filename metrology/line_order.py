"""Measures whether the lines of the pages of a book are in the order of the page.

An evaluation tool, outside the package: it helps a doc-steward to decide
whether to declare the rule ReadingOrderIsLineOrder (see
docs/rules_configurable.md), which asserts that the lines of a page, read in the
order of the layout text, go down the page.

It runs the extraction stage of the converter of the book and prints:
- whether the book declares the rule;
- the pages where a line stands above the line that precedes it (a climb of the
  baseline, counted without any tolerance), their number, the number of climbs,
  and the first ones (page, number of climbs, the two lines);
- how many warnings the rule raised during that extraction (it raises them only
  when the book declares it).

A book of one column has no climb; the page of a book with a sidebar or two
columns may have some.

Usage: see metrology/README.md.
"""

import argparse
import logging

from book_under_measure import BookUnderMeasure
from pdf_source import PdfSource


class WarningCapture(logging.Handler):
    """Keeps the warnings that the converter logs, instead of printing them."""

    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


class LineOrderMeasure:
    RULE_NAME = "ReadingOrderIsLineOrder"
    # What the warnings of that rule say
    WARNING_MARK = "is declared to hold"
    # How many pages with a climb are shown
    SAMPLES = 6

    def __init__(self, book: BookUnderMeasure) -> None:
        self.book = book

    def report(self) -> str:
        capture = WarningCapture()
        logging.getLogger().addHandler(capture)
        logging.getLogger().setLevel(logging.WARNING)
        registry = self.book.extract()
        total_pages = self.book.structural_info.total_page_number
        pages_with_a_climb = 0
        climbs = 0
        samples = []
        for page_number in range(total_pages):
            aligned = registry.get(page_number)
            if aligned is None:
                continue
            baselines = [
                (line.line_index, line.geometry_lines[0].baseline_in_points)
                for line in aligned.lines
                if line.has_geometry
            ]
            page_climbs = [
                (previous, following)
                for previous, following in zip(baselines, baselines[1:])
                if following[1] > previous[1]
            ]
            if page_climbs:
                pages_with_a_climb += 1
                climbs += len(page_climbs)
                if len(samples) < self.SAMPLES:
                    samples.append((page_number + 1, len(page_climbs), page_climbs[0]))
        warnings = sum(self.WARNING_MARK in message for message in capture.messages)
        holds = self.book.structural_info.rule_holds(self.RULE_NAME)
        lines = [
            f"{self.book.name} | {self.RULE_NAME} declared: {holds} | "
            f"pages with a climb: {pages_with_a_climb} of {total_pages} | "
            f"climbs: {climbs} | warnings of the rule: {warnings}"
        ]
        lines.extend(f"    {sample}" for sample in samples)
        return "\n".join(lines)


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "book_repository",
        type=PdfSource.of_repository,
        help="the clone of a book repository (jejune_doc_...): the converter of "
        "the book is read as well as its pdf",
    )
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    print(LineOrderMeasure(BookUnderMeasure(arguments.book_repository)).report())


if __name__ == "__main__":
    main()
