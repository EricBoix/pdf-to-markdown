"""Lists the (font, size) pairs of a pdf that set a few spans, with how they are used.

An evaluation tool, outside the package: a narrower view of what
geometry_candidate.py reports for the named styles (title, footnote reference,
caption, lead words of the lists). It answers the question "what is this font?":
for each pair whose font name holds the given text, the number of its spans and
how many of them are the only text of their line, next to the body size of the
book.

Usage: see metrology/README.md.
"""

import argparse
import logging

from geometry_candidate import GeometryCandidate
from pdf_source import PdfSource


class FontPairs:
    def __init__(
        self,
        label: str,
        pdf_path: str,
        font_fragment: str,
        minimum_spans: int,
        every: int,
        tolerance: int,
    ) -> None:
        self.font_fragment = font_fragment
        self.minimum_spans = minimum_spans
        self.candidate = GeometryCandidate(label, pdf_path, every, tolerance)

    def report(self) -> str:
        pairs, _entirely, _holding = self.candidate.pair_statistics()
        lines = [
            f"{self.candidate.label}: the body size is "
            f"{self.candidate.body_size} tenths of a point",
            "",
            "| font | size (tenths) | spans | alone on their line |",
            "|---|---|---|---|",
        ]
        for (font, size), statistics in sorted(pairs.items()):
            if self.font_fragment in font and statistics.spans >= self.minimum_spans:
                lines.append(
                    f"| {font} | {size} | {statistics.spans} | "
                    f"{statistics.alone_on_their_line} |"
                )
        return "\n".join(lines)


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    PdfSource.add_arguments(parser)
    parser.add_argument(
        "--font",
        default="",
        help="only the fonts whose name holds this text (default: all of them)",
    )
    parser.add_argument(
        "--minimum-spans",
        type=int,
        default=3,
        help="only the pairs that set at least that many spans (default: 3)",
    )
    parser.add_argument(
        "--every",
        type=int,
        default=1,
        help="read one page out of this many (default: all of them)",
    )
    parser.add_argument(
        "--tolerance", type=int, default=3, help="baseline tolerance in points"
    )
    return parser.parse_args()


def main():
    logging.disable(logging.CRITICAL)
    arguments = parse_arguments()
    for source in arguments.sources:
        print(
            FontPairs(
                source.name,
                source.pdf_path,
                arguments.font,
                arguments.minimum_spans,
                arguments.every,
                arguments.tolerance,
            ).report()
        )


if __name__ == "__main__":
    main()
