import re
from typing import Sequence

from ..GeometryDeclaration import GeometryDeclaration
from ..Span import Span
from .TypoRule import TypoRule


class FootnoteReferenceIsSetInASmallerSize(TypoRule):
    """The number that a page ends with is a footnote reference, not part of the
    sentence, when it is set in a size that the book reserves for them.

    A reference follows the last sentence of a page ("...in the same system.11")
    and hides its end from the rules that decide whether the text of the next page
    continues it: "years,2" does not end with a comma, "costs 3.5" ends with a
    digit that belongs to the sentence. The size tells them apart, whatever the
    characters around the number. The reference stays in the text: the rules are
    asked about the sentence without it.

    The sizes are those of the style "footnote_reference" that the book declares in
    its geometry (GeometryDeclaration.styles: the effective size of the fragments
    in tenths of a point, see FragmentSize): the geometry layer tags the spans of
    that style. The number must be read entirely from one fragment, right after the text that the sentence
    ends with (the page may end with a pull quote or a box, so it is not always
    the last fragment of the page). The superscript flag and the colour of a span
    are not available from the text extractor (see docs/rules_possible.md), and a
    size alone would take for references the small page numbers of a table of
    contents: a book declares the rule only where the sizes are those of its
    footnotes.

    Action site: ParagraphMerger, which hands the rules the last sentence of a
    page without its reference.
    Trap: a rule that holds without any declared footnote reference style.
    """

    COMPARED_LETTERS = 20

    @staticmethod
    def _letters(text: str) -> str:
        return re.sub(r"\s+", "", text)

    def without_the_reference(
        self,
        sentence_text: str,
        spans: Sequence[Span],
    ) -> str:
        """The text of the last sentence of a page, less the footnote reference
        that it ends with: the digits at its end, when the page holds a span made
        of these digits alone, in a declared size, right after the text that the
        sentence ends with (the spans are those of the page in reading order, see
        PageGeometry.spans). The sentence is not the last text of the page when a
        pull quote or a box ends it, hence the span is searched for."""
        reference_match = re.search(r"\d+$", sentence_text)
        if reference_match is None:
            return sentence_text
        reference = reference_match.group()
        core = self._letters(sentence_text[: reference_match.start()])
        previous_text = ""
        for span in spans:
            if not span.text.strip():
                continue
            if (
                span.text.strip() == reference
                and GeometryDeclaration.FOOTNOTE_REFERENCE in span.styles
                and previous_text
                and core.endswith(previous_text[-self.COMPARED_LETTERS :])
            ):
                return sentence_text[: reference_match.start()]
            previous_text = self._letters(span.text)
        return sentence_text
