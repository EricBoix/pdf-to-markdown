import difflib
import re

from .AlignedLine import AlignedLine
from .AlignedPage import AlignedPage
from .DiagnosticsReporter import DiagnosticsReporter
from .GeometryLine import GeometryLine
from .PageGeometry import PageGeometry


class LineAligner:
    """Finds, for each line of the text of a page, the geometry line that is the
    same line of the page.

    The text of the page is the text (the layout text of pypdf): the geometry only
    annotates it, so the alignment never changes the text. Two lines are the same
    line when their keys are equal, the key being the text without any whitespace
    (the two views of a page disagree about spaces, not about letters). Three
    steps, each on what the one before left:

    1. In order: the keys of the lines and of the geometry lines go through a
       longest common subsequence. Equal keys in the same order are matched.
    2. Out of order: a line still unmatched takes an equal geometry line anywhere
       on the page, the first one from the top when several are equal (no book of
       the catalog has such a tie).
    3. Merge: a line still unmatched takes two or three geometry lines that are
       still free, consecutive among the free ones, whose keys, ordered from left
       to right and put end to end, equal its key.

    A line that no step matched has no geometry: the page is reported with a
    warning and the line keeps its text alone.
    """

    MAXIMUM_MERGED_LINES = 3
    WHITESPACE = re.compile(r"\s+")
    WARNED_TEXT_LENGTH = 60

    def __init__(self, diagnostics: DiagnosticsReporter | None = None) -> None:
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)

    def align(
        self, page_text: str, geometry: PageGeometry, page_number: int
    ) -> AlignedPage:
        rows = self._rows_of(page_text)
        geometry_lines = geometry.lines
        matches = self._match_in_order(rows, geometry_lines)
        self._match_leftovers(rows, geometry_lines, matches)
        self._merge_runs(rows, geometry_lines, matches)
        used = {index for indices in matches.values() for index in indices}
        aligned = AlignedPage(
            lines=tuple(
                AlignedLine(
                    line_index,
                    text,
                    tuple(geometry_lines[index] for index in matches.get(position, ())),
                )
                for position, (line_index, text, _) in enumerate(rows)
            ),
            unused_geometry_lines=tuple(
                line for index, line in enumerate(geometry_lines) if index not in used
            ),
        )
        self._report(aligned, page_number)
        return aligned

    def _rows_of(self, page_text: str) -> list[tuple[int, str, str]]:
        """The non-empty lines of the text: (place in the text, line, key)."""
        rows = []
        for line_index, line in enumerate(page_text.split("\n")):
            key = self.WHITESPACE.sub("", line)
            if key:
                rows.append((line_index, line, key))
        return rows

    @staticmethod
    def _match_in_order(
        rows: list[tuple[int, str, str]], geometry_lines: tuple[GeometryLine, ...]
    ) -> dict[int, tuple[int, ...]]:
        matcher = difflib.SequenceMatcher(
            None,
            [key for _, _, key in rows],
            [line.key for line in geometry_lines],
            autojunk=False,
        )
        matches: dict[int, tuple[int, ...]] = {}
        for block in matcher.get_matching_blocks():
            for offset in range(block.size):
                matches[block.a + offset] = (block.b + offset,)
        return matches

    @staticmethod
    def _match_leftovers(
        rows: list[tuple[int, str, str]],
        geometry_lines: tuple[GeometryLine, ...],
        matches: dict[int, tuple[int, ...]],
    ) -> None:
        used = {index for indices in matches.values() for index in indices}
        for position, (_, _, key) in enumerate(rows):
            if position in matches:
                continue
            for index, line in enumerate(geometry_lines):
                if index not in used and line.key == key:
                    matches[position] = (index,)
                    used.add(index)
                    break

    def _merge_runs(
        self,
        rows: list[tuple[int, str, str]],
        geometry_lines: tuple[GeometryLine, ...],
        matches: dict[int, tuple[int, ...]],
    ) -> None:
        used = {index for indices in matches.values() for index in indices}
        free = [index for index in range(len(geometry_lines)) if index not in used]
        for position, (_, _, key) in enumerate(rows):
            if position in matches:
                continue
            found = self._run_making(key, free, geometry_lines)
            if found is not None:
                matches[position] = found
                for index in found:
                    free.remove(index)

    def _run_making(
        self,
        key: str,
        free: list[int],
        geometry_lines: tuple[GeometryLine, ...],
    ) -> tuple[int, ...] | None:
        for size in range(2, self.MAXIMUM_MERGED_LINES + 1):
            for start in range(len(free) - size + 1):
                window = free[start : start + size]
                from_left_to_right = sorted(
                    window, key=lambda index: geometry_lines[index].x_pt
                )
                if (
                    "".join(geometry_lines[index].key for index in from_left_to_right)
                    == key
                ):
                    return tuple(window)
        return None

    def _report(self, aligned: AlignedPage, page_number: int) -> None:
        without_geometry = aligned.lines_without_geometry
        if without_geometry:
            first = self.WHITESPACE.sub(" ", without_geometry[0].text).strip()
            self._diagnostics.warn(
                f"Page {page_number}: {len(without_geometry)} of "
                f"{len(aligned.lines)} lines have no geometry (the first is "
                f"{first[: self.WARNED_TEXT_LENGTH]!r}): they keep their text alone."
            )
        if aligned.unused_geometry_lines:
            self._diagnostics.debug(
                f"Page {page_number}: {len(aligned.unused_geometry_lines)} geometry "
                f"line(s) serve no line of the text."
            )
