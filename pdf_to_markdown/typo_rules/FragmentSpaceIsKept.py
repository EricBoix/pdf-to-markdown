import re

from ..AlignedLine import AlignedLine
from ..AlignedPage import AlignedPage
from ..GeometryDeclaration import GeometryDeclaration
from .TypoRuleForGeometry import TypoRuleForGeometry


class FragmentSpaceIsKept(TypoRuleForGeometry):
    """A space that the pdf sets as a fragment of its own is a space of the text:
    "I\\xa0haven't" reads "I haven't", never "Ihaven't", and the lone " " before a
    ligature reads "angels floating", never "angelsfloating".

    The layout mode of pypdf does not keep it when the fragments around it are
    all given the same x by the pdf (the text position is not advanced between
    them): each fragment then looks like a jump backwards, opens a group of its
    own, no padding is computed between the groups and the fragment holding only
    the space (plain or non-breaking) is dropped as blank. The words are glued.
    The ligatures ("fl", "fi") and the initials of the chapters set the fragments
    that way.

    The geometry layer reads the fragment as the visitor of pypdf hands it over
    (FragmentReader keeps those that hold a space). This rule puts a space back in
    the text of a line where a span holds a space and the text has no whitespace.

    Boundary: only the places among the letters of a line that the spans hold a
    space at, and only on a line whose letters are those of its spans (a line that
    the alignment took from several geometry lines in another order is left as it
    is). A space at the start or at the end of a line adds nothing, and a space
    that the text already holds is not doubled. The space that is put back is a
    plain space: the text of a page is ASCII (see TextExtractor).

    Order: the rule is applied before FootnoteMarkIsDropped (see
    TypoRuleRegister). The alignment describes the lines as the layout text has
    them, and a line whose letters were changed by a rule applied before this one
    is left as it is, so a line holding a footnote mark would keep its glued words
    if the mark were dropped first.

    Action site: TextExtractor.extract_all.
    """

    SPACES = (" ", "\xa0")
    WHITESPACE = re.compile(r"\s+")

    def apply_to_page(
        self,
        page_text: str,
        aligned_page: AlignedPage,
        geometry_declaration: GeometryDeclaration,
    ) -> str:
        lines = page_text.split("\n")
        for aligned_line in aligned_page.lines:
            # The alignment describes the line as the layout text had it: a line
            # that a rule applied before this one has rewritten (a dropped mark,
            # for instance) has other letters, and the places of the gaps no
            # longer stand where the spans say.
            if self.WHITESPACE.sub("", lines[aligned_line.line_index]) != (
                self.WHITESPACE.sub("", aligned_line.text)
            ):
                continue
            gaps = self._gaps(aligned_line)
            if gaps:
                lines[aligned_line.line_index] = self._with_spaces(
                    lines[aligned_line.line_index], gaps
                )
        return "\n".join(lines)

    def _gaps(self, aligned_line: AlignedLine) -> set[int]:
        """The number of letters (whitespace left out) that precede each
        space of the spans, empty when the spans do not read the
        line."""
        letters_of_the_line = self.WHITESPACE.sub("", aligned_line.text)
        gaps: set[int] = set()
        letter_count = 0
        for span in aligned_line.spans:
            for character in span.text:
                if character in self.SPACES:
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
