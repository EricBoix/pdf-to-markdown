import re

from ..AlignedLine import AlignedLine
from ..AlignedPage import AlignedPage
from ..GeometryDeclaration import GeometryDeclaration
from .TypoRuleForGeometry import TypoRuleForGeometry


class NonBreakingSpaceIsKept(TypoRuleForGeometry):
    """A non-breaking space of the pdf is a space of the text: "I\\xa0haven't"
    reads "I haven't", never "Ihaven't".

    The layout mode of pypdf does not keep it when the fragments around it are
    all given the same x by the pdf (the text position is not advanced between
    them): each fragment then looks like a jump backwards, opens a group of its
    own, no padding is computed between the groups and the fragment holding only
    the non-breaking space is dropped as blank. The words are glued.

    The geometry layer reads the fragment as the visitor of pypdf hands it over
    (FragmentReader keeps those that hold a non-breaking space). This rule puts a
    space back in the text of a line where a span holds a non-breaking space and
    the text has no whitespace.

    Boundary: only the places among the letters of a line that the spans hold a
    non-breaking space at, and only on a line whose letters are those of its spans
    (a line that the alignment took from several geometry lines in another order
    is left as it is). A non-breaking space at the start or at the end of a line
    adds nothing. The space that is put back is a plain space: the text of a page
    is ASCII (see TextExtractor).

    Action site: TextExtractor.extract_all.
    """

    NON_BREAKING_SPACE = "\xa0"
    WHITESPACE = re.compile(r"\s+")

    def apply_to_page(
        self,
        page_text: str,
        aligned_page: AlignedPage,
        geometry_declaration: GeometryDeclaration,
    ) -> str:
        lines = page_text.split("\n")
        for aligned_line in aligned_page.lines:
            gaps = self._gaps(aligned_line)
            if gaps:
                lines[aligned_line.line_index] = self._with_spaces(
                    lines[aligned_line.line_index], gaps
                )
        return "\n".join(lines)

    def _gaps(self, aligned_line: AlignedLine) -> set[int]:
        """The number of letters (whitespace left out) that precede each
        non-breaking space of the spans, empty when the spans do not read the
        line."""
        letters_of_the_line = self.WHITESPACE.sub("", aligned_line.text)
        gaps: set[int] = set()
        letter_count = 0
        for span in aligned_line.spans:
            for character in span.text:
                if character == self.NON_BREAKING_SPACE:
                    gaps.add(letter_count)
                elif not character.isspace():
                    letter_count += 1
        # A gap at the start or at the end of the line separates nothing
        gaps.discard(0)
        gaps.discard(letter_count)
        spans_read = "".join(
            self.WHITESPACE.sub("", span.text) for span in aligned_line.spans
        )
        return gaps if spans_read == letters_of_the_line else set()

    def _with_spaces(self, line: str, gaps: set[int]) -> str:
        kept: list[str] = []
        letter_count = 0
        for character in line:
            if character.isspace():
                kept.append(character)
                continue
            if letter_count in gaps and kept and not kept[-1].isspace():
                kept.append(" ")
            kept.append(character)
            letter_count += 1
        return "".join(kept)
