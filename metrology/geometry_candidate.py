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
- the candidates for the named styles (title, footnote reference, caption, lead
  words of the lists): the (font, size) pairs whose spans behave as such a text
  does, each with its counts and its first spans, and the `styles` that they
  would make;
- the candidate declaration, as the Python text of a `GeometryDeclaration`;
- the margins of that declaration: the decisions that lie at a declared number
  (a baseline joined at the tolerance, one just beyond it, a mark at the maximum
  offset, one just beyond it);
- on request (--short-last-lines), the pages whose last line is short: the
  candidates for the flag `paragraph_fits_on_page`, which stays a belief of the
  steward (see docs/design_exact_geometry.md).

Usage: see metrology/README.md.
"""

import argparse
import collections
import dataclasses
import logging
import re

from pypdf import PdfReader

from pdf_source import PdfSource
from pdf_to_markdown import (
    FragmentReader,
    FragmentSize,
    GeometryBuilder,
    GeometryDeclaration,
    MatrixProduct,
    Span,
    SpanRole,
)


@dataclasses.dataclass
class PairStatistics:
    """What the spans set in one font and size are seen to be."""

    spans: int = 0
    characters: int = 0
    # The spans that are the only text of their line
    alone_on_their_line: int = 0
    # The spans made of digits only
    digits_only: int = 0
    # The spans that start a line, are a few words long, and are followed on the
    # line by a span set in another font
    lead_words: int = 0
    examples: list[tuple[int, str]] = dataclasses.field(default_factory=list)
    digit_examples: list[tuple[int, str]] = dataclasses.field(default_factory=list)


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
    # A style is proposed only for a font and size seen at least that often
    MINIMUM_SPANS_FOR_A_STYLE = 3
    # A lead word is that many words long at most
    MAXIMUM_LEAD_WORDS = 3
    # A font is proposed for the captions when that share of the lines that hold
    # it are set in it entirely, and it sets at least that many lines
    MINIMUM_CAPTION_LINE_SHARE = 0.8
    MINIMUM_CAPTION_LINES = 10
    # The examples of a style that the report shows
    MAXIMUM_STYLE_EXAMPLES = 2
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

    def raised_candidates_of_a_shared_size(self) -> dict[int, collections.Counter]:
        """The raised mark candidates of the sizes that candidate_declaration does
        not propose because other text shares them: their marks can only be named
        by style (GeometryDeclaration.raised_mark_minimum_offset)."""
        proposed = self.candidate_declaration().raised_mark_sizes_in_tenths
        return {
            size: offsets
            for size, offsets in self.raised_candidates().items()
            if size not in proposed and sum(offsets.values()) >= self.MINIMUM_COUNT
        }

    def _raised_marks_by_style_report(self) -> list[str]:
        shared = self.raised_candidates_of_a_shared_size()
        if not shared:
            return []
        offsets = [offset for counter in shared.values() for offset in counter]
        pairs = ", ".join(f"(None, {size})" for size in sorted(shared))
        return [
            "",
            "### Candidate declaration of the raised marks by style",
            "",
            "These sizes have raised digits and symbols, but other text shares "
            "them, so a size cannot name the marks. They can be named by the "
            "style of the footnote references, with the offsets seen (the "
            "fragments of the style made of digits alone that sit between the "
            "minimum and the maximum offset above a line are the marks). Check "
            "that the style is only that of the references: the share of its "
            "digits that sit raised is above.",
            "",
            "```python",
            "geometry = GeometryDeclaration(",
            f"    baseline_tolerance={self.tolerance},",
            f"    raised_mark_minimum_offset={min(offsets)},",
            f"    raised_mark_maximum_offset={max(offsets)},",
            "    styles={",
            f"        GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({{{pairs}}}),",
            "    },",
            ")",
            "```",
        ]

    # ---- styles ---------------------------------------------------------

    @property
    def body_font(self) -> str:
        """The font that most of the body size is set in."""
        return self.size_fonts[self.body_size].most_common(1)[0][0]

    def pair_statistics(self):
        """For each (font, size) pair, what its spans are seen to be, and for each
        font, how many lines it sets entirely and how many lines hold it."""
        builder = GeometryBuilder(
            GeometryDeclaration(baseline_tolerance=self.tolerance)
        )
        pairs: dict[tuple[str, int], PairStatistics] = collections.defaultdict(
            PairStatistics
        )
        entirely: collections.Counter = collections.Counter()
        holding: collections.Counter = collections.Counter()
        for page_number, spans in self.pages.items():
            for line in builder.build(spans).lines:
                texts = [span for span in line.spans if span.text.strip()]
                for font in {span.base_font_name for span in texts}:
                    holding[font] += 1
                if len({span.base_font_name for span in texts}) == 1 and texts:
                    entirely[texts[0].base_font_name] += 1
                for index, span in enumerate(texts):
                    statistics = pairs[(span.base_font_name, span.size_in_tenths)]
                    statistics.spans += 1
                    statistics.characters += len(span.text.strip())
                    statistics.alone_on_their_line += len(texts) == 1
                    statistics.digits_only += span.text.strip().isdigit()
                    statistics.lead_words += (
                        index == 0
                        and len(texts) > 1
                        and len(span.text.split()) <= self.MAXIMUM_LEAD_WORDS
                        and texts[1].base_font_name != span.base_font_name
                    )
                    shown = " ".join(span.text.split())[: self.LAST_LINE_START_LENGTH]
                    if len(statistics.examples) < self.MAXIMUM_STYLE_EXAMPLES:
                        statistics.examples.append((page_number, shown))
                    if (
                        span.text.strip().isdigit()
                        and len(statistics.digit_examples) < self.MAXIMUM_STYLE_EXAMPLES
                    ):
                        statistics.digit_examples.append((page_number, shown))
        return pairs, entirely, holding

    def style_candidates(
        self,
    ) -> dict[str, list[tuple[str | None, int | None, PairStatistics]]]:
        """The (font, size) pairs that look like a style, by kind (the names of
        the styles that the rules read, then "lead_word"): a font and size larger
        than the body whose spans are mostly alone on their line (title), a size
        smaller than the body whose spans are mostly digits (footnote_reference),
        a font that is no body font, is set mostly below the body size and sets
        whole lines (caption: its sizes are left open), a (font, size) whose spans
        mostly start a line as a few words followed by another font (lead_word). The steward checks
        each one on the pages."""
        pairs, entirely, holding = self.pair_statistics()
        initial_sizes = set(self.initial_candidates())
        found: dict[str, list] = {
            GeometryDeclaration.TITLE: [],
            GeometryDeclaration.FOOTNOTE_REFERENCE: [],
            GeometryDeclaration.CAPTION: [],
            "lead_word": [],
        }
        for (font, size), statistics in sorted(pairs.items()):
            if statistics.spans < self.MINIMUM_SPANS_FOR_A_STYLE:
                continue
            if (
                size > self.body_size
                and size not in initial_sizes
                and statistics.alone_on_their_line / statistics.spans
                >= self.MINIMUM_SHARE
            ):
                found[GeometryDeclaration.TITLE].append((font, size, statistics))
            if (
                size < self.body_size
                and statistics.digits_only / statistics.spans >= self.MINIMUM_SHARE
            ):
                found[GeometryDeclaration.FOOTNOTE_REFERENCE].append(
                    (
                        None,
                        size,
                        dataclasses.replace(
                            statistics, examples=statistics.digit_examples
                        ),
                    )
                )
        # A font that sets the caption: no body font, set mostly below the body
        # size and in whole lines
        small_characters: collections.Counter = collections.Counter()
        font_characters: collections.Counter = collections.Counter()
        font_spans: collections.Counter = collections.Counter()
        font_examples: dict[str, list[tuple[int, str]]] = {}
        for (font, size), statistics in pairs.items():
            font_characters[font] += statistics.characters
            font_spans[font] += statistics.spans
            if size < self.body_size:
                small_characters[font] += statistics.characters
            font_examples.setdefault(font, statistics.examples)
        caption_fonts = set()
        for font in sorted(font_spans):
            if (
                font != self.body_font
                and font_spans[font] >= self.MINIMUM_SPANS_FOR_A_STYLE
                and holding[font] >= self.MINIMUM_CAPTION_LINES
                and entirely[font] / holding[font] >= self.MINIMUM_CAPTION_LINE_SHARE
                and small_characters[font] / font_characters[font] >= self.MINIMUM_SHARE
            ):
                caption_fonts.add(font)
                statistics = PairStatistics(
                    spans=font_spans[font], examples=font_examples[font]
                )
                found[GeometryDeclaration.CAPTION].append((font, None, statistics))
        for (font, size), statistics in sorted(pairs.items()):
            if (
                font not in caption_fonts
                and font != self.body_font
                and statistics.spans >= self.MINIMUM_SPANS_FOR_A_STYLE
                and statistics.lead_words / statistics.spans >= self.MINIMUM_SHARE
            ):
                found["lead_word"].append((font, size, statistics))
        return found

    def _styles_report(self) -> list[str]:
        candidates = self.style_candidates()
        lines = [
            "",
            "### Candidates for the styles",
            "",
            "Each is a (font, size) pair, or a font alone (size left open) for the "
            "captions. A candidate is no more than what its "
            "spans look like: the steward checks the pages, and keeps what the "
            "rules should read.",
            "",
        ]
        for kind, entries in candidates.items():
            lines.append(f"- {kind}:" + (" none" if not entries else ""))
            for font, size, statistics in entries:
                size_text = "any size" if size is None else f"{size} tenths"
                lines.append(
                    f"  - ({font!r}, {size!r}): {statistics.spans} spans at "
                    f"{size_text}, e.g. "
                    + ", ".join(
                        f"page {page}: {text!r}" for page, text in statistics.examples
                    )
                )
        proposed = {kind: entries for kind, entries in candidates.items() if entries}
        if proposed:
            lines += ["", "```python", "styles={"]
            for kind, entries in proposed.items():
                name = (
                    f"GeometryDeclaration.{kind.upper()}"
                    if kind != "lead_word"
                    else f'"lead_word_in_<style>"'
                )
                pairs_text = ", ".join(
                    f"({font!r}, {size!r})" for font, size, _ in entries
                )
                lines.append(f"    {name}: frozenset({{{pairs_text}}}),")
            lines += ["}", "```"]
        return lines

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
        lines += self._styles_report()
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
        ]
        lines += self._raised_marks_by_style_report()
        lines += [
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
    PdfSource.add_arguments(parser)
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
    for source in arguments.sources:
        print(
            GeometryCandidate(
                source.name,
                source.pdf_path,
                arguments.every,
                arguments.tolerance,
                arguments.short_last_lines,
            ).report()
        )


if __name__ == "__main__":
    main()
