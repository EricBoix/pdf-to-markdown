"""Measure the alignment of geometry lines (pypdf visitor) with layout-mode lines.

pypdf gives two views of a page, built by two separate pipelines: the layout
text (extract_text in layout mode: the text, with its padding) and the visitor
fragments (visitor_text: x, y, font size, no padding). Two operations follow:

  grouping  builds geometry lines from the fragments of the visitor view,
            by baseline (it uses the y of the fragments)
  matching  finds, for each layout line, the geometry line that is the same
            line of the page (it compares their text)

This tool runs both and counts what fails. Definitions: see README.md.

Stages, per page (a page is aligned when every layout line is matched and every
geometry line is used):

  S0  fixed 3 point baseline tolerance, content only, order kept
  S1  baseline tolerance tied to the font size, content only, order kept
  S2  S1, then the leftover lines matched out of order by content (first come
      on ties)
  S3  S2, but ties resolved with the padding of the layout line
      (x_pt is about intercept + slope * x_int, fitted on the page)
  S4  S3, then run-in merges: several geometry lines, concatenated, equal a
      layout line

Whitespace is removed on both sides before comparing.

Units: x_pt is the x of a fragment or geometry line (visitor view), in points;
x_int is the padding of a layout line (layout view), an integer count of spaces.

Usage: see README.md. Reads PDF files only; writes nothing but its stdout.
"""

import argparse
import difflib
import json
import logging
import re
import statistics
import sys

from pypdf import PdfReader
from pypdf._text_extraction import mult


class AlignmentMeasure:
    FIXED_TOLERANCE = 3.0
    SIZE_TOLERANCE_FACTOR = 0.5
    STAGES = ("S0", "S1", "S2", "S3", "S4")
    MAXIMUM_MERGED_LINES = 3
    MAXIMUM_TIE_EXAMPLES = 8
    MAXIMUM_UNMATCHED_EXAMPLES = 12
    FIRST_WORDS_COUNT = 8
    NO_WHITESPACE = re.compile(r"\s+")

    def squeeze(self, text):
        return self.NO_WHITESPACE.sub("", text)

    # ---- reading a page -------------------------------------------------

    def read_fragments(self, page):
        fragments = []

        def visitor(text, cm_matrix, tm_matrix, font_dict, font_size):
            if not text or not text.strip():
                return
            matrix = mult(tm_matrix, cm_matrix)
            if abs(matrix[0]) < abs(matrix[1]):
                return  # rotated text, which layout mode strips too
            if matrix[4] < 0:
                return  # junk fragment outside the page
            fragments.append(
                {
                    "text": text,
                    "x_pt": matrix[4],
                    "y": matrix[5],
                    "size": abs(font_size * matrix[3]),
                }
            )

        page.extract_text(visitor_text=visitor)
        return fragments

    def read_layout(self, page):
        rows = []
        for raw_line in page.extract_text(extraction_mode="layout").split("\n"):
            key = self.squeeze(raw_line)
            if key:
                rows.append(
                    {
                        "key": key,
                        "text": " ".join(raw_line.split()),
                        "x_int": len(raw_line) - len(raw_line.lstrip(" ")),
                    }
                )
        return rows

    def first_words(self, layout):
        if not layout:
            return "(no text)"
        return " ".join(layout[0]["text"].split()[: self.FIRST_WORDS_COUNT])

    def group_lines(self, fragments, size_tied):
        ordered = sorted(
            fragments, key=lambda fragment: (-fragment["y"], fragment["x_pt"])
        )
        lines = []
        for fragment in ordered:
            if lines:
                line = lines[-1]
                if size_tied:
                    limit = self.SIZE_TOLERANCE_FACTOR * max(
                        line["size"], fragment["size"]
                    )
                else:
                    limit = self.FIXED_TOLERANCE
                if abs(fragment["y"] - line["y"]) <= limit:
                    line["fragments"].append(fragment)
                    if fragment["size"] > line["size"]:
                        line["size"] = fragment["size"]
                        line["y"] = fragment["y"]
                    continue
            lines.append(
                {
                    "fragments": [fragment],
                    "size": fragment["size"],
                    "y": fragment["y"],
                }
            )
        for line in lines:
            line["fragments"].sort(key=lambda fragment: fragment["x_pt"])
            line["key"] = self.squeeze(
                "".join(fragment["text"] for fragment in line["fragments"])
            )
            line["x_pt"] = line["fragments"][0]["x_pt"]
        return [line for line in lines if line["key"]]

    # ---- matching -------------------------------------------------------

    def match_in_order(self, layout, geometry):
        matcher = difflib.SequenceMatcher(
            None,
            [row["key"] for row in layout],
            [line["key"] for line in geometry],
            autojunk=False,
        )
        pairs = {}
        for block in matcher.get_matching_blocks():
            for offset in range(block.size):
                pairs[block.a + offset] = block.b + offset
        return pairs

    def fit_x_int_to_x_pt(self, layout, geometry, pairs):
        points = [
            (layout[layout_index]["x_int"], geometry[geometry_index]["x_pt"])
            for layout_index, geometry_index in pairs.items()
        ]
        if len(points) < 3 or len({x_int for x_int, _ in points}) < 2:
            return None
        mean_x_int = statistics.fmean(x_int for x_int, _ in points)
        mean_x_pt = statistics.fmean(x_pt for _, x_pt in points)
        spread = sum((x_int - mean_x_int) ** 2 for x_int, _ in points)
        slope = (
            sum((x_int - mean_x_int) * (x_pt - mean_x_pt) for x_int, x_pt in points)
            / spread
        )
        intercept = mean_x_pt - slope * mean_x_int
        residuals = [abs(x_pt - (intercept + slope * x_int)) for x_int, x_pt in points]
        return intercept, slope, statistics.median(residuals)

    def match_leftovers(self, layout, geometry, pairs, fit, use_x_int, ties):
        used = set(pairs.values())
        for layout_index, row in enumerate(layout):
            if layout_index in pairs:
                continue
            candidates = [
                geometry_index
                for geometry_index, line in enumerate(geometry)
                if geometry_index not in used and line["key"] == row["key"]
            ]
            if not candidates:
                continue
            first = candidates[0]
            chosen = first
            if len(candidates) > 1 and fit is not None:
                intercept, slope, _ = fit
                expected_x_pt = intercept + slope * row["x_int"]
                chosen = min(
                    candidates,
                    key=lambda geometry_index: abs(
                        geometry[geometry_index]["x_pt"] - expected_x_pt
                    ),
                )
            if len(candidates) > 1:
                ties.append((layout_index, first, chosen, len(candidates)))
            pairs[layout_index] = chosen if use_x_int else first
            used.add(pairs[layout_index])
        return pairs

    def merge_runs(self, layout, geometry, pairs):
        used = set(pairs.values())
        free = [
            geometry_index
            for geometry_index in range(len(geometry))
            if geometry_index not in used
        ]
        for layout_index, row in enumerate(layout):
            if layout_index in pairs:
                continue
            found = None
            for size in range(2, self.MAXIMUM_MERGED_LINES + 1):
                for start in range(len(free) - size + 1):
                    window = free[start : start + size]
                    ordered = sorted(
                        window,
                        key=lambda geometry_index: geometry[geometry_index]["x_pt"],
                    )
                    joined = "".join(geometry[index]["key"] for index in ordered)
                    if joined == row["key"]:
                        found = window
                        break
                if found:
                    break
            if found:
                pairs[layout_index] = found[0]
                for geometry_index in found:
                    free.remove(geometry_index)
                    used.add(geometry_index)
        return pairs, used

    # ---- measuring a book -----------------------------------------------

    def measure_page(self, page, page_index, ties_record):
        layout = self.read_layout(page)
        fragments = self.read_fragments(page)
        fixed = self.group_lines(fragments, size_tied=False)
        tied = self.group_lines(fragments, size_tied=True)

        pairs_fixed = self.match_in_order(layout, fixed)
        pairs_tied = self.match_in_order(layout, tied)
        fit = self.fit_x_int_to_x_pt(layout, tied, pairs_tied)

        ties = []
        pairs_first = self.match_leftovers(
            layout, tied, dict(pairs_tied), fit, False, ties
        )
        pairs_padding = self.match_leftovers(
            layout, tied, dict(pairs_tied), fit, True, []
        )
        pairs_merged, used_merged = self.merge_runs(layout, tied, dict(pairs_padding))

        for layout_index, first, chosen, count in ties:
            ties_record["total"] += 1
            if first != chosen:
                ties_record["padding_changes_choice"] += 1
                if len(ties_record["examples"]) < self.MAXIMUM_TIE_EXAMPLES:
                    ties_record["examples"].append(
                        {
                            "page": page_index,
                            "text": layout[layout_index]["key"][:40],
                            "x_int": layout[layout_index]["x_int"],
                            "x_pt_first": round(tied[first]["x_pt"], 1),
                            "x_pt_by_x_int": round(tied[chosen]["x_pt"], 1),
                            "candidates": count,
                        }
                    )

        outcomes = {
            "S0": (pairs_fixed, len(set(pairs_fixed.values())), fixed),
            "S1": (pairs_tied, len(set(pairs_tied.values())), tied),
            "S2": (pairs_first, len(set(pairs_first.values())), tied),
            "S3": (pairs_padding, len(set(pairs_padding.values())), tied),
            "S4": (pairs_merged, len(used_merged), tied),
        }
        return layout, outcomes, fit

    def measure_book(self, label, path):
        reader = PdfReader(path)
        aligned = {stage: 0 for stage in self.STAGES}
        matched = {stage: 0 for stage in self.STAGES}
        lines_on_aligned_pages = {stage: 0 for stage in self.STAGES}
        unmatched_examples = []
        first_words_of_failing_pages = {}
        failing = {stage: [] for stage in self.STAGES}
        ties_record = {"total": 0, "padding_changes_choice": 0, "examples": []}
        fit_residuals = []
        layout_line_count = 0
        for page_index, page in enumerate(reader.pages):
            try:
                layout, outcomes, fit = self.measure_page(page, page_index, ties_record)
            except Exception as error:  # noqa: BLE001
                print(f"{label} page {page_index}: {error!r}", file=sys.stderr)
                continue
            layout_line_count += len(layout)
            if fit is not None:
                fit_residuals.append(fit[2])
            for stage, (pairs, used_count, geometry) in outcomes.items():
                matched[stage] += len(pairs)
                if len(pairs) == len(layout) and used_count == len(geometry):
                    aligned[stage] += 1
                    lines_on_aligned_pages[stage] += len(layout)
                else:
                    failing[stage].append(page_index)
            if failing["S1"][-1:] == [page_index]:
                first_words_of_failing_pages[str(page_index)] = self.first_words(layout)
            pairs_s4 = outcomes["S4"][0]
            for layout_index, row in enumerate(layout):
                if (
                    layout_index not in pairs_s4
                    and len(unmatched_examples) < self.MAXIMUM_UNMATCHED_EXAMPLES
                ):
                    unmatched_examples.append(
                        {"page": page_index, "text": row["text"][:70]}
                    )
        return {
            "book": label,
            "pages": len(reader.pages),
            "layout_lines": layout_line_count,
            "aligned_pages": aligned,
            "matched_layout_lines": matched,
            "layout_lines_on_aligned_pages": lines_on_aligned_pages,
            "unmatched_layout_lines_S4_examples": unmatched_examples,
            "first_words_of_failing_pages_S1": first_words_of_failing_pages,
            "failing_pages_S1": failing["S1"],
            "failing_pages_S4": failing["S4"],
            "ties": ties_record["total"],
            "ties_where_padding_changes_choice": ties_record["padding_changes_choice"],
            "tie_examples": ties_record["examples"],
            "median_fit_residual_points": (
                round(statistics.median(fit_residuals), 2) if fit_residuals else None
            ),
        }


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "book",
        nargs="+",
        metavar="LABEL=PDF_PATH",
        help="a label for the report, an equals sign, the path of a PDF file",
    )
    return parser.parse_args()


def main():
    logging.disable(logging.CRITICAL)  # pypdf warns on every rotated page
    measure = AlignmentMeasure()
    results = []
    for book in parse_arguments().book:
        label, _, path = book.partition("=")
        results.append(measure.measure_book(label, path))
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
