"""Write measures_result.md from the JSON report of align_measure.py.

Everything that is a number or a list comes from the JSON report. The
conditions of the run (date, commits, pypdf version) are given as arguments,
because the report does not hold them. The observations are conclusions, so
they are written by hand in their own file and appended as they are (a top
heading of that file becomes a second-level heading).

Usage: see metrology/README.md and docs/Layout_vs_position/README.md. Reads the
report (and the observations file), and writes the Markdown on its standard
output or in --output.
"""

import argparse
import datetime
import json
import sys
import textwrap

import pypdf

from align_measure import AlignmentMeasure


class MeasuresResultWriter:
    WIDTH = 78
    UNMATCHED_TEXT_LIMIT = 70

    def __init__(self, reports, conditions, observations):
        self.reports = reports
        self.conditions = conditions
        self.observations = observations

    # ---- helpers --------------------------------------------------------

    def name(self, label):
        return label.replace("_", " ")

    def paragraph(self, text):
        return textwrap.fill(
            text, self.WIDTH, break_long_words=False, break_on_hyphens=False
        )

    def bullet(self, text):
        return textwrap.fill(
            text,
            self.WIDTH,
            initial_indent="- ",
            subsequent_indent="  ",
            break_long_words=False,
            break_on_hyphens=False,
        )

    def percent(self, part, total):
        return f"{100 * part / total:.2f} %" if total else "n/a"

    def table(self, header, rows):
        separator = ["---"] + ["---:"] * (len(header) - 1)
        lines = []
        for cells in (header, separator, *rows):
            lines.append("| " + " | ".join(str(cell) for cell in cells) + " |")
        return lines

    def stage_table(self, first_column, counts_of):
        header = ["Book", first_column, *AlignmentMeasure.STAGES]
        rows = []
        for report in self.reports:
            counts = counts_of(report)
            rows.append(
                [
                    self.name(report["book"]),
                    counts["total"],
                    *(counts["by_stage"][stage] for stage in AlignmentMeasure.STAGES),
                ]
            )
        return self.table(header, rows)

    # ---- sections -------------------------------------------------------

    def title(self):
        return [
            "# Measures of the alignment of layout lines and geometry lines",
            "",
            self.paragraph(
                "Result of one execution of `align_measure.py` (see `README.md` "
                "for the stages and the fields)."
            ),
            "",
            self.paragraph(
                "Page numbers in this document are 0-based indexes of the pages "
                "of the PDF file, as pypdf counts them (`reader.pages[index]`). "
                "They are neither the page numbers shown by a PDF viewer, which "
                "start at 1 (index 449 is page 450 in a viewer), nor the page "
                "numbers printed in the book."
            ),
            "",
        ]

    def conditions_section(self):
        conditions = self.conditions
        lines = ["## Conditions", ""]
        lines.append(self.bullet(f"Date: {conditions['date']}."))
        lines.append(
            self.bullet(f"Code: pdf-to-markdown `{conditions['code_commit']}`.")
        )
        lines.append(self.bullet(f"pypdf {conditions['pypdf_version']}."))
        if conditions["book_commits"]:
            commits = ", ".join(
                f"{self.name(label)} `{commit}`"
                for label, commit in conditions["book_commits"]
            )
            lines.append(
                self.bullet(
                    "PDF files: the `original_data` of the catalog books, at "
                    + commits
                    + "."
                )
            )
        for note in conditions["notes"]:
            lines.append(self.bullet(note))
        lines.append("")
        return lines

    def stages_section(self):
        fixed = AlignmentMeasure.FIXED_TOLERANCE
        factor = AlignmentMeasure.SIZE_TOLERANCE_FACTOR
        merged = AlignmentMeasure.MAXIMUM_MERGED_LINES
        lines = ["## Stages, as the Python code defines them", ""]
        lines.append(
            self.paragraph(
                "The stages are cumulative steps of the class `AlignmentMeasure` "
                "in `align_measure.py`. Every page is measured at every stage, "
                "on the same fragments and the same layout lines. Before "
                "grouping, `read_fragments` drops the empty fragments, the "
                "rotated ones (`abs(matrix[0]) < abs(matrix[1])`) and those at a "
                "negative x_pt."
            )
        )
        lines.append("")
        for text in (
            f"**S0**: `group_lines(size_tied=False)`. A fragment joins the "
            f"current geometry line when its baseline is within "
            f"`FIXED_TOLERANCE` ({fixed} points) of the line. Then "
            f"`match_in_order`: the keys of the layout lines and of the "
            f"geometry lines go through `difflib.SequenceMatcher`, and equal "
            f"keys in the same order are matched.",
            f"**S1**: the same matching, with `group_lines(size_tied=True)`. "
            f"The tolerance is `SIZE_TOLERANCE_FACTOR` ({factor}) times the "
            f"larger font size of the line and of the fragment, in points.",
            "**S2**: S1, then `match_leftovers(use_x_int=False)`. A layout "
            "line still unmatched takes an equal geometry line anywhere on the "
            "page. When several are equal (a tie), the first in page order "
            "wins.",
            "**S3**: S2, but `match_leftovers(use_x_int=True)`. A tie goes to "
            "the geometry line whose x_pt is nearest to "
            "`intercept + slope * x_int`, a line fitted on the page by "
            "`fit_x_int_to_x_pt` from the pairs of S1. Without a tie, S3 is "
            "identical to S2.",
            f"**S4**: S3, then `merge_runs`. A layout line still unmatched "
            f"takes two or three geometry lines (`MAXIMUM_MERGED_LINES`, "
            f"{merged}) that are still free and consecutive in the list of "
            f"free lines, and whose keys, sorted by x_pt and concatenated, "
            f"equal its key.",
        ):
            lines.append(self.bullet(text))
        lines.append("")
        lines.append(
            self.paragraph(
                "A page is aligned at a stage when every layout line is matched "
                "and every geometry line is used. A key is the text of a line "
                "without any whitespace."
            )
        )
        lines.append("")
        return lines

    def aligned_sections(self):
        lines = ["## Pages aligned, by stage", ""]
        lines += self.stage_table(
            "Pages",
            lambda report: {
                "total": report["pages"],
                "by_stage": report["aligned_pages"],
            },
        )
        lines += ["", "## Layout lines matched, by stage", ""]
        lines += self.stage_table(
            "Lines",
            lambda report: {
                "total": report["layout_lines"],
                "by_stage": report["matched_layout_lines"],
            },
        )
        lines.append("")
        return lines

    def failing_pages_section(self):
        lines = ["## Pages that do not align", ""]
        lines.append(
            self.paragraph(
                "The pages that do not align at S1, each with the first words of "
                "its first non-empty layout line, to recognise the page. A page "
                'marked "fixed at S4" aligns at S4. S4 only adds matches, so '
                "every page that fails at S4 is also in these lists."
            )
        )
        lines.append("")
        for report in self.reports:
            failing_s1 = report["failing_pages_S1"]
            failing_s4 = set(report["failing_pages_S4"])
            first_words = report.get("first_words_of_failing_pages_S1", {})
            lines.append(f"### {self.name(report['book'])}")
            lines.append("")
            count = f"{len(failing_s1)} pages fail at S1, {len(failing_s4)} at S4"
            lines.append(count + (" (no page fails)." if not failing_s1 else "."))
            lines.append("")
            for page_index in failing_s1:
                words = first_words.get(str(page_index), "")
                status = "" if page_index in failing_s4 else " (fixed at S4)"
                text = (
                    f"page {page_index}: {words}{status}"
                    if words
                    else (f"page {page_index}{status}")
                )
                lines.append(self.bullet(text))
            if failing_s1:
                lines.append("")
        return lines

    def unmatched_section(self):
        limit = AlignmentMeasure.MAXIMUM_UNMATCHED_EXAMPLES
        lines = [f"## Unmatched layout lines at S4 (first {limit} per book)", ""]
        lines.append(
            f"The texts are cut at {self.UNMATCHED_TEXT_LIMIT} characters by "
            "the tool."
        )
        lines.append("")
        for report in self.reports:
            lines.append(f"### {self.name(report['book'])}, unmatched lines")
            lines.append("")
            examples = report["unmatched_layout_lines_S4_examples"]
            if not examples:
                lines.append("No unmatched layout line.")
            for example in examples:
                lines.append(self.bullet(f"page {example['page']}: {example['text']}"))
            lines.append("")
        return lines

    def padding_section(self):
        lines = ["## Padding (x_int) against x_pt", ""]
        rows = [
            [
                self.name(report["book"]),
                report["ties"],
                report["ties_where_padding_changes_choice"],
                f"{report['median_fit_residual_points']} pt",
            ]
            for report in self.reports
        ]
        lines += self.table(
            ["Book", "Ties", "x_int changes the choice", "Median x_pt fit error"],
            rows,
        )
        lines.append("")
        return lines

    def coverage_section(self):
        lines = ["## Coverage when a layout line has no match", ""]
        lines.append("Two policies for a layout line that has no match:")
        lines.append("")
        lines.append(
            self.bullet(
                "Page-level fallback: a page that is not aligned gets no "
                "geometry at all, so all its lines fall back to the text "
                "without annotation."
            )
        )
        lines.append(
            self.bullet(
                "Line-level fallback: only the unmatched lines fall back. The "
                "matched lines of the same page keep their geometry."
            )
        )
        lines.append("")
        for stage in ("S4", "S1"):
            lines.append(f"At stage {stage}:")
            lines.append("")
            rows = []
            for report in self.reports:
                total = report["layout_lines"]
                page_level = report["layout_lines_on_aligned_pages"][stage]
                line_level = report["matched_layout_lines"][stage]
                rows.append(
                    [
                        self.name(report["book"]),
                        total,
                        f"{page_level} ({self.percent(page_level, total)})",
                        f"{line_level} ({self.percent(line_level, total)})",
                        f"{total - page_level} / {total - line_level}",
                    ]
                )
            lines += self.table(
                ["Book", "Lines", "Page-level", "Line-level", "Lost (page / line)"],
                rows,
            )
            lines.append("")
        return lines

    def render(self):
        lines = []
        for section in (
            self.title(),
            self.conditions_section(),
            self.stages_section(),
            self.aligned_sections(),
            self.failing_pages_section(),
            self.unmatched_section(),
            self.padding_section(),
            self.coverage_section(),
        ):
            lines += section
        text = "\n".join(lines).rstrip("\n") + "\n"
        if self.observations:
            observations = self.observations.strip("\n")
            if observations.startswith("# "):
                observations = "#" + observations  # a top heading becomes a section
            text += "\n" + observations + "\n"
        return text


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("report", help="the JSON report of align_measure.py")
    parser.add_argument("--output", help="the Markdown file to write (default: stdout)")
    parser.add_argument(
        "--observations",
        help="a Markdown file of hand-written observations, appended as it is",
    )
    parser.add_argument(
        "--date",
        default=datetime.date.today().isoformat(),
        help="date of the run (default: today)",
    )
    parser.add_argument(
        "--code-commit", required=True, help="commit of pdf-to-markdown that was run"
    )
    parser.add_argument(
        "--pypdf-version",
        default=pypdf.__version__,
        help="version of pypdf (default: the installed one)",
    )
    parser.add_argument(
        "--book-commit",
        action="append",
        default=[],
        metavar="NAME=COMMIT",
        help="commit of a book repository, one per book (repeatable)",
    )
    parser.add_argument(
        "--note",
        action="append",
        default=[],
        help="a free line for the conditions (repeatable)",
    )
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    with open(arguments.report) as report_file:
        reports = json.load(report_file)
    observations = ""
    if arguments.observations:
        with open(arguments.observations) as observations_file:
            observations = observations_file.read()
    conditions = {
        "date": arguments.date,
        "code_commit": arguments.code_commit,
        "pypdf_version": arguments.pypdf_version,
        "book_commits": [tuple(book.split("=", 1)) for book in arguments.book_commit],
        "notes": arguments.note,
    }
    text = MeasuresResultWriter(reports, conditions, observations).render()
    if arguments.output:
        with open(arguments.output, "w") as output_file:
            output_file.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
