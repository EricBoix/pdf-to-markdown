from ..AlignedPage import AlignedPage
from ..PagePlan import PageComment
from .TypoRule import TypoRule


class ReadingOrderIsLineOrder(TypoRule):
    """The reading order of a page is the extractor's line order (top to bottom,
    one text flow).

    The converter relies on it everywhere it reads the text of a page. Traps: the
    pages of the page comments of the document must strictly increase (see
    PagePlacer), and, inside a page, the lines of the text must go down the
    page: the baseline of a line never stands higher than that of the line before
    it by more than the declared baseline tolerance (see order_violations_of_page,
    read from the geometry of the page, see docs/rules_configurable.md).
    """

    def order_violations_of_page(
        self, page_number: int, aligned_page: AlignedPage, baseline_tolerance: int
    ) -> list[str]:
        """What contradicts the rule inside a page: a line of the text, among
        those that have geometry, whose highest baseline is above the lowest
        baseline of the line before it by more than the tolerance (the baselines
        are in points, the higher the larger). A line cut into several geometry
        lines (a heading set on another baseline than the text that follows it)
        spans from its highest baseline to its lowest."""
        violations = []
        lines = [line for line in aligned_page.lines if line.has_geometry]
        for previous, current in zip(lines, lines[1:]):
            previous_lowest = min(
                geometry_line.baseline_in_points
                for geometry_line in previous.geometry_lines
            )
            current_highest = max(
                geometry_line.baseline_in_points
                for geometry_line in current.geometry_lines
            )
            if current_highest > previous_lowest + baseline_tolerance:
                violations.append(
                    f"The rule {self.name} is declared to hold but on page "
                    f"{page_number + 1} the line {current.line_index + 1} of the "
                    f"text stands above the line {previous.line_index + 1} that "
                    f"precedes it: the lines are not in the order of the page."
                )
        return violations

    def order_violations(
        self, page_breaks_with_context: list[tuple[PageComment, str]]
    ) -> list[str]:
        """What contradicts the rule in the page breaks of a document, given in
        reading order each with a description of what it stands before: a page
        that comes back or comes twice, i.e. a document not in the order of its
        pages (e.g. a text moved across a page break)."""
        violations = []
        for (previous, previous_before), (current, current_before) in zip(
            page_breaks_with_context, page_breaks_with_context[1:]
        ):
            previous_pdf_page = previous.page_layout.page_number + 1
            current_pdf_page = current.page_layout.page_number + 1
            if current_pdf_page <= previous_pdf_page:
                violations.append(
                    f"The rule {self.name} is declared to hold but the page break "
                    f"to pdf page {current_pdf_page} ({current_before}) "
                    f"follows the one to pdf page {previous_pdf_page} "
                    f"({previous_before}): the pages are not in order."
                )
        return violations
