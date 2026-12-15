"""Proposes a geometry declaration for a book and reports its margins.

An evaluation tool, outside the package: the converter compares whole numbers that
a doc-steward declares (see GeometryDeclaration and docs/design_exact_geometry.md),
and this tool helps to find them. It may compute decimals, counts and statistics
freely, and what it prints is a candidate: the steward asserts every value by
looking at the pages, then declares it.

For each PDF it prints, as Markdown:
- the sizes of the text (the effective size in tenths of a point) with their
  counts, flagging the sizes that lie close to a rounding boundary;
- the candidates for the raised marks (short digits or symbols, smaller than the
  body, set above the baseline of a line) and for the initials (a large single
  letter), with the offsets seen;
- the candidate declaration, as the Python text of a `GeometryDeclaration`;
- the margins of that declaration: the decisions that lie at a declared number
  (a baseline joined at the tolerance, one just beyond it, a mark at the maximum
  offset, one just beyond it);
- on request (--short-last-lines), the pages whose last line is short: the
  candidates for the flag `paragraph_fits_on_page`, which stays a belief of the
  steward (see docs/design_exact_geometry.md).

Usage: see README.md.
"""

import argparse
import collections
import logging
import re

from pypdf import PdfReader

from pdf_to_markdown import (
    FragmentReader,
    FragmentSize,
    GeometryBuilder,
    GeometryDeclaration,
    MatrixProduct,
    Span,
    SpanRole,
)


class GeometryCandidate:
    # A raised mark size is proposed when it is seen at least that often (a book
    # may have a single mark: Zen has one "*"), the steward decides
    MINIMUM_COUNT = 1
    # An initial is set at least that many times larger than the body
    INITIAL_SIZE_FACTOR = 2
    # A size is proposed only when that share of its spans are such candidates:
    # a size that other text is set in cannot name the marks (the references of
    # The Mind Illuminated are set in a size that its sidebars share)
    MINIMUM_SHARE = 0.5
    # A size is flagged when its tenths lie that close to a rounding boundary
    # (a half tenth): the rounding of such a size can flip with the noise
    SIZE_BOUNDARY_MARGIN = 0.1
    # A page with fewer lines has no last line worth measuring (a title page)
    MINIMUM_LINES_FOR_A_LAST_LINE = 4
    # The characters of a last line that the report shows
    LAST_LINE_START_LENGTH = 40
    # The pages that a margin lists
    MAXIMUM_LISTED_PAGES = 8
    # The examples of the text set in a size that the report shows
    MAXIMUM_SIZE_EXAMPLES = 3
    # A raised mark: a few digits, or one or two symbols
    MARK_TEXT = re.compile(r"^(?:\d{1,3}|[^\w\s]{1,2})$")
    TENTHS = FragmentSize.TENTHS_PER_POINT

    def __init__(
        self,
        label: str,
        path: str,
        every: int,
        tolerance: int,
        short_last_lines: int | None = None,
    ) -> None:
        self.label = label
        self.tolerance = tolerance
        self.short_last_lines = short_last_lines
        # For each page, how many columns of the layout text its last line ends
        # before the longest line of the page, and the start of that last line
        self.last_line_deficits: dict[int, tuple[int, str]] = {}
        self.pages: dict[int, list[Span]] = {}
        self.size_counts: collections.Counter = collections.Counter()
        # The number of characters set in each size: the body is the size that
        # most of the text is set in, not the one of most spans
        self.size_characters: collections.Counter = collections.Counter()
        # For each size in tenths, the distance of its decimal value to the nearest
        # rounding boundary, in tenths (0.5 is far, 0 is on the boundary)
        self.size_margins: dict[int, float] = {}
        # For each size in tenths, the first spans set in it (page, text): what
        # kind of text a size names (a title, a legend, a mark...)
        self.size_examples: dict[int, list[tuple[int, str]]] = collections.defaultdict(
            list
        )
        # The fonts that each size is set in, with their characters
        self.size_fonts: dict[int, collections.Counter] = collections.defaultdict(
            collections.Counter
        )
        reader = PdfReader(path)
        fragment_reader = FragmentReader()
        for page_number in range(0, len(reader.pages), every):
            page = reader.pages[page_number]
            try:
                self.pages[page_number] = fragment_reader.read(page)
                self._count_sizes(page)
                self._keep_examples(page_number, self.pages[page_number])
                if short_last_lines is not None:
                    self._measure_last_line(page_number, page)
            except NotImplementedError:
                continue

    # ---- reading --------------------------------------------------------

    def _count_sizes(self, page) -> None:
        def count(text, cm_matrix, tm_matrix, font_dict, font_size):
            product = MatrixProduct.of(tm_matrix, cm_matrix)
            if not text.strip() or product.is_rotated or product.e < 0:
                return
            exact_tenths = abs(font_size * product.d) * self.TENTHS
            in_tenths = round(exact_tenths)
            self.size_counts[in_tenths] += 1
            self.size_characters[in_tenths] += len(text.strip())
            distance = abs(abs(exact_tenths - in_tenths) - 0.5)
            self.size_margins[in_tenths] = min(
                self.size_margins.get(in_tenths, 0.5), distance
            )

        page.extract_text(visitor_text=count)

    def _keep_examples(self, page_number: int, spans: list[Span]) -> None:
        for span in spans:
            text = span.text.strip()
            if not text:
                continue
            self.size_fonts[span.size_in_tenths][span.base_font_name] += len(text)
            examples = self.size_examples[span.size_in_tenths]
            if len(examples) < self.MAXIMUM_SIZE_EXAMPLES:
                examples.append((page_number, text[: self.LAST_LINE_START_LENGTH]))

    def _measure_last_line(self, page_number: int, page) -> None:
        lines = [
            line.rstrip()
            for line in page.extract_text(extraction_mode="layout").split("\n")
            if line.strip()
        ]
        if len(lines) >= self.MINIMUM_LINES_FOR_A_LAST_LINE:
            deficit = max(len(line) for line in lines) - len(lines[-1])
            self.last_line_deficits[page_number] = (deficit, lines[-1].strip())

    # ---- candidates -----------------------------------------------------

    @property
    def body_size(self) -> int:
        return self.size_characters.most_common(1)[0][0]

    def _body_lines(self, spans: list[Span]):
        body = [span for span in spans if span.size_in_tenths == self.body_size]
        return (
            GeometryBuilder(GeometryDeclaration(baseline_tolerance=self.tolerance))
            .build(body)
            .lines
        )

    def raised_candidates(self) -> dict[int, collections.Counter]:
        """For each size smaller than the body, the offsets (in points above the
        baseline of the nearest body line below) of the short digits and symbols
        of that size."""
        body_points = round(self.body_size / self.TENTHS)
        candidates: dict[int, collections.Counter] = collections.defaultdict(
            collections.Counter
        )
        for spans in self.pages.values():
            lines = self._body_lines(spans)
            for span in spans:
                if span.size_in_tenths >= self.body_size or not self.MARK_TEXT.match(
                    span.text.strip()
                ):
                    continue
                below = [
                    line.baseline_in_points
                    for line in lines
                    if line.baseline_in_points <= span.baseline_in_points
                ]
                if not below:
                    continue
                offset = span.baseline_in_points - max(below)
                if 0 < offset <= body_points:
                    candidates[span.size_in_tenths][offset] += 1
        return candidates

    def initial_candidates(self) -> collections.Counter:
        """The sizes of the single letters set at least INITIAL_SIZE_FACTOR times
        larger than the body."""
        sizes: collections.Counter = collections.Counter()
        for spans in self.pages.values():
            for span in spans:
                text = span.text.strip()
                if (
                    len(text) == 1
                    and text.isalpha()
                    and span.size_in_tenths >= self.INITIAL_SIZE_FACTOR * self.body_size
                ):
                    sizes[span.size_in_tenths] += 1
        return sizes

    def _share(self, size: int, candidates: int) -> float:
        return candidates / self.size_counts[size]

    def candidate_declaration(self) -> GeometryDeclaration:
        raised = {
            size: offsets
            for size, offsets in self.raised_candidates().items()
            if sum(offsets.values()) >= self.MINIMUM_COUNT
            and self._share(size, sum(offsets.values())) >= self.MINIMUM_SHARE
        }
        initials = {
            size
            for size, count in self.initial_candidates().items()
            if self._share(size, count) >= self.MINIMUM_SHARE
        }
        maximum_offset = max(
            (offset for offsets in raised.values() for offset in offsets), default=0
        )
        return GeometryDeclaration(
            baseline_tolerance=self.tolerance,
            raised_mark_sizes_in_tenths=frozenset(raised),
            raised_mark_maximum_offset=maximum_offset,
            initial_sizes_in_tenths=frozenset(initials),
        )

    # ---- margins --------------------------------------------------------

    def tolerance_margin(self, declaration: GeometryDeclaration):
        """The baselines that a decision of the tolerance lies on: those joined to
        a line at exactly the tolerance, and those left out just beyond it."""
        special = (
            declaration.raised_mark_sizes_in_tenths
            | declaration.initial_sizes_in_tenths
        )
        at_limit: list[int] = []
        just_beyond: list[int] = []
        for page_number, spans in self.pages.items():
            body = sorted(
                (span for span in spans if span.size_in_tenths not in special),
                key=lambda span: (-span.baseline_in_points, span.x_pt),
            )
            line_baseline = None
            for span in body:
                if line_baseline is not None:
                    distance = line_baseline - span.baseline_in_points
                    if distance == declaration.baseline_tolerance:
                        at_limit.append(page_number)
                    elif distance == declaration.baseline_tolerance + 1:
                        just_beyond.append(page_number)
                    if distance <= declaration.baseline_tolerance:
                        continue
                line_baseline = span.baseline_in_points
        return at_limit, just_beyond

    def offset_margin(self, declaration: GeometryDeclaration):
        """The raised marks at exactly the maximum offset, and those on a line of
        their own whose nearest line below is just beyond it."""
        at_limit: list[int] = []
        just_beyond: list[int] = []
        builder = GeometryBuilder(declaration)
        for page_number, spans in self.pages.items():
            lines = builder.build(spans).lines
            body_baselines = [
                line.baseline_in_points
                for line in lines
                if any(span.role is SpanRole.BODY for span in line.spans)
            ]
            for line in lines:
                for span in line.spans:
                    if span.role is not SpanRole.RAISED_MARK:
                        continue
                    below = [
                        baseline
                        for baseline in body_baselines
                        if baseline <= span.baseline_in_points
                    ]
                    if not below:
                        continue
                    offset = span.baseline_in_points - max(below)
                    if offset == declaration.raised_mark_maximum_offset:
                        at_limit.append(page_number)
                    elif offset == declaration.raised_mark_maximum_offset + 1:
                        just_beyond.append(page_number)
        return at_limit, just_beyond

    # ---- report ---------------------------------------------------------

    def _pages_text(self, pages: list[int]) -> str:
        shown = sorted(set(pages))[: self.MAXIMUM_LISTED_PAGES]
        more = len(set(pages)) - len(shown)
        return ", ".join(str(page) for page in shown) + (
            f" (and {more} more)" if more > 0 else ""
        )

    @staticmethod
    def _frozenset_text(sizes) -> str:
        return (
            "frozenset({" + ", ".join(str(size) for size in sorted(sizes)) + "})"
            if sizes
            else "frozenset()"
        )

    def report(self) -> str:
        declaration = self.candidate_declaration()
        lines = [f"## {self.label.replace('_', ' ')}", ""]
        lines.append(
            f"{len(self.pages)} pages read. Page numbers are 0-based indexes. "
            f"The body size (most of the text) is {self.body_size} tenths "
            f"({self.body_size / self.TENTHS} points)."
        )
        lines += ["", "### Sizes (effective size in tenths of a point)", ""]
        for size, count in sorted(self.size_counts.items(), key=lambda item: -item[1]):
            flag = (
                "  <- close to a rounding boundary"
                if self.size_margins[size] < self.SIZE_BOUNDARY_MARGIN
                else ""
            )
            lines.append(
                f"- {size}: {count} spans, {self.size_characters[size]} characters{flag}"
            )
            fonts = ", ".join(
                f"{font} ({characters})"
                for font, characters in self.size_fonts[size].most_common()
            )
            lines.append(f"  - fonts (characters): {fonts}")
            if size != self.body_size:
                for page_number, text in self.size_examples[size]:
                    lines.append(f"  - page {page_number}: {text!r}")
        lines += ["", "### Candidates for the raised marks", ""]
        raised = self.raised_candidates()
        if not raised:
            lines.append("None.")
        for size, offsets in sorted(raised.items()):
            count = sum(offsets.values())
            lines.append(
                f"- size {size}: {count} spans ({self._share(size, count):.0%} of "
                f"the spans of that size), offsets in points "
                f"{dict(sorted(offsets.items()))}"
            )
        lines += ["", "### Candidates for the initials", ""]
        initials = self.initial_candidates()
        if not initials:
            lines.append("None.")
        for size, count in sorted(initials.items()):
            lines.append(
                f"- size {size}: {count} spans ({self._share(size, count):.0%} of "
                f"the spans of that size)"
            )
        lines += [
            "",
            "### Candidate declaration",
            "",
            "To check on the pages before it is declared. A size is proposed only "
            f"when at least {self.MINIMUM_SHARE:.0%} of its spans are candidates: "
            "a size that other text shares cannot name the marks.",
            "",
            "```python",
            "geometry = GeometryDeclaration(",
            f"    baseline_tolerance={declaration.baseline_tolerance},",
            f"    raised_mark_sizes_in_tenths="
            f"{self._frozenset_text(declaration.raised_mark_sizes_in_tenths)},",
            f"    raised_mark_maximum_offset={declaration.raised_mark_maximum_offset},",
            f"    initial_sizes_in_tenths="
            f"{self._frozenset_text(declaration.initial_sizes_in_tenths)},",
            ")",
            "```",
            "",
            "### Margins of the candidate",
            "",
        ]
        tolerance_at, tolerance_beyond = self.tolerance_margin(declaration)
        lines.append(
            f"- Tolerance {declaration.baseline_tolerance}: "
            f"{len(tolerance_at)} spans joined at exactly the tolerance, "
            f"{len(tolerance_beyond)} left out just beyond it."
        )
        if tolerance_at or tolerance_beyond:
            lines.append(
                f"  Pages: {self._pages_text(tolerance_at + tolerance_beyond)}."
            )
        if declaration.raised_mark_sizes_in_tenths:
            offset_at, offset_beyond = self.offset_margin(declaration)
            lines.append(
                f"- Maximum offset {declaration.raised_mark_maximum_offset}: "
                f"{len(offset_at)} marks at exactly the maximum, "
                f"{len(offset_beyond)} just beyond it."
            )
            if offset_at or offset_beyond:
                lines.append(f"  Pages: {self._pages_text(offset_at + offset_beyond)}.")
        flagged = [
            size
            for size, margin in self.size_margins.items()
            if margin < self.SIZE_BOUNDARY_MARGIN
        ]
        lines.append(
            f"- Sizes close to a rounding boundary: {sorted(flagged) or 'none'}."
        )
        if self.short_last_lines is not None:
            lines += self._short_last_lines_report()
        return "\n".join(lines) + "\n"

    def _short_last_lines_report(self) -> list[str]:
        short = {
            page_number: deficit
            for page_number, deficit in self.last_line_deficits.items()
            if deficit[0] >= self.short_last_lines
        }
        lines = [
            "",
            "### Pages whose last line is short",
            "",
            f"The last line of these pages ends at least {self.short_last_lines} "
            f"columns of the layout text before the longest line of the page: "
            f"{len(short)} of {len(self.last_line_deficits)} pages. They are "
            f"candidates for `paragraph_fits_on_page`, which stays a belief of "
            f"the steward: a page whose paragraph ends on a full line (the last "
            f"page of a chapter, say) is not listed, and a short line may be a "
            f"heading or a figure legend.",
            "",
        ]
        for page_number, (deficit, text) in sorted(short.items()):
            lines.append(
                f"- page {page_number} ({deficit} columns): "
                f"{text[: self.LAST_LINE_START_LENGTH]!r}"
            )
        return lines


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("books", nargs="+", metavar="LABEL=PDF_PATH")
    parser.add_argument(
        "--every",
        type=int,
        default=1,
        help="read one page out of this many (default: all of them)",
    )
    parser.add_argument(
        "--tolerance", type=int, default=3, help="baseline tolerance in points"
    )
    parser.add_argument(
        "--short-last-lines",
        type=int,
        metavar="COLUMNS",
        help="also list the pages whose last line ends at least that many columns "
        "of the layout text before the longest line of the page",
    )
    return parser.parse_args()


def main():
    logging.disable(logging.CRITICAL)
    arguments = parse_arguments()
    print("# Candidate geometry declarations\n")
    for book in arguments.books:
        label, path = book.split("=", 1)
        print(
            GeometryCandidate(
                label,
                path,
                arguments.every,
                arguments.tolerance,
                arguments.short_last_lines,
            ).report()
        )


if __name__ == "__main__":
    main()
