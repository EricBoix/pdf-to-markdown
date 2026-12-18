from .DiagnosticsReporter import DiagnosticsReporter
from .DroppedFootnoteMark import DroppedFootnoteMark
from .ConverterNote import ConverterNote
from .FragmentReader import FragmentReader
from .PageNote import PageNote
from .GeometryBuilder import GeometryBuilder
from .LineAligner import LineAligner
from .PageGeometryRegistry import PageGeometryRegistry
from .TextSanitizer import TextSanitizer
from .typo_rules import (
    SpacedEllipsisIsAnEllipsis,
    LayoutTextCarriesIndentationAndColumns,
    DiacriticsFoldToBaseLetters,
    IllustrationRepeatingBodyIsDropped,
    FootnoteMarkIsDropped,
    IndentationIsCountedFromTheDeclaredOrigin,
    ReadingOrderIsLineOrder,
)


class TextExtractor:
    """
    Pre-extracts text from all PDF pages before chapter breaking begins.
    This separates the text extraction concern from DocumentBreaker.

    The text that comes out is ASCII (see TextSanitizer.sanitize_characters and,
    for a document holding the rule SpacedEllipsisIsAnEllipsis, its ellipses
    spelled "..."), but for the characters that no folding covers: they stay in
    the text and the trap of DiacriticsFoldToBaseLetters reports them with their
    page. This is the only place where the text of the pages is folded. Whatever reads it downstream (the regexes
    of a StructuralInfo, the sanitizing of a book, the typos to fix...) is thus
    written against ASCII text, and nothing needs to fold the text again.

    Mind that some characters fold to several ASCII characters: an em dash
    becomes "--", an ellipsis "...", a smiling face ":-)". A regex that
    stood for such a character with a single wildcard (".") has to spell what
    it folds to.
    """

    def __init__(
        self,
        reader,
        structural_info,
        diagnostics: DiagnosticsReporter | None = None,
        page_geometries: PageGeometryRegistry | None = None,
    ) -> None:
        self.reader = reader
        self.structural_info = structural_info
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        # The rules (None when the document does not hold them) come from the
        # structural information
        self._spaced_ellipsis_rule = structural_info.rule_if_holds(
            SpacedEllipsisIsAnEllipsis.name
        )
        self._layout_rule = structural_info.rule_if_holds(
            LayoutTextCarriesIndentationAndColumns.name
        )
        self._folding_rules = structural_info.character_folding_rules()
        self._diacritics_rule = structural_info.rule_if_holds(
            DiacriticsFoldToBaseLetters.name
        )
        self._illustration_rule = structural_info.rule_if_holds(
            IllustrationRepeatingBodyIsDropped.name
        )
        self._reading_order_rule = structural_info.rule_if_holds(
            ReadingOrderIsLineOrder.name
        )
        # The geometry of the pages, read next to the text and aligned with its
        # lines (None: it is not read)
        self._page_geometries = page_geometries
        self._line_aligner = LineAligner(self._diagnostics)
        # The rules that rewrite the text of a page from its geometry (see
        # TypoRuleForGeometry)
        self._geometry_rules = structural_info.geometry_rules()
        held_geometry_rules = {rule.name for rule in self._geometry_rules}
        if (
            FootnoteMarkIsDropped.name in held_geometry_rules
            and not structural_info.geometry_declares_raised_marks()
        ):
            # Rule FootnoteMarkIsDropped (its trap), see docs/rules_configurable.md
            self._diagnostics.warn(
                "The rule FootnoteMarkIsDropped holds but the structural "
                "information declares no raised mark (geometry: a size, or a "
                "minimum offset with the style of the footnote references): "
                "nothing is dropped."
            )
        if (
            IndentationIsCountedFromTheDeclaredOrigin.name in held_geometry_rules
            and not structural_info.geometry_declares_indentation_origin()
        ):
            # Rule IndentationIsCountedFromTheDeclaredOrigin (its trap), see
            # docs/rules_configurable.md
            self._diagnostics.warn(
                "The rule IndentationIsCountedFromTheDeclaredOrigin holds but the "
                "structural information declares no indentation origin "
                "(geometry): nothing is padded."
            )
        # For each page, the number of whitespaces that were removed from the
        # indentation of its first line (see ExtractedPage).
        self.removed_first_line_indentations: dict[int, int] = {}
        # The footnote marks that the rule FootnoteMarkIsDropped dropped, in
        # reading order (see DroppedFootnoteMarkPlacer).
        self.dropped_footnote_marks: list[DroppedFootnoteMark] = []
        # What the extraction dropped from the pages, as notes of the markdown
        # (the rotated text, see FragmentReader)
        self.page_notes: list[PageNote] = []

    @staticmethod
    def _first_line_indentation(text: str) -> int:
        for line in text.split("\n"):
            if line.strip():
                return len(line) - len(line.lstrip(" "))
        return 0

    def _apply_geometry_rules(self, page_number: int, page_text: str) -> str:
        """The text of the page rewritten by the rules that hold, from the
        geometry that was read for it (the text is left as it is for a page
        without geometry)."""
        aligned_page = self._page_geometries.get(page_number)
        if aligned_page is None:
            return page_text
        for rule in self._geometry_rules:
            if isinstance(rule, FootnoteMarkIsDropped):
                self.dropped_footnote_marks.extend(
                    rule.dropped_marks(page_number, page_text, aligned_page)
                )
            page_text = rule.apply_to_page(
                page_text,
                aligned_page,
                self.structural_info.geometry_declaration(page_number),
            )
        return page_text

    def _folded(self, fragment_text: str) -> str:
        """The text of a fragment as the text of the page is: tabs turned into
        spaces and folded to ASCII."""
        return TextSanitizer.sanitize_characters(
            fragment_text.replace("\t", " "), self._folding_rules
        )

    def _keep_geometry(self, page_number: int, original_page, page_text: str) -> None:
        """Reads the geometry of the page (its lines, from the fragments of the
        visitor, with the declaration of the book for the page) and aligns it
        with the lines of the text of the page."""
        fragment_reader = FragmentReader(fold=self._folded)
        try:
            spans = fragment_reader.read(original_page)
        except NotImplementedError:
            self._diagnostics.warn(
                f"The geometry of page {page_number} cannot be read: its lines "
                f"keep their text alone."
            )
            return
        if any(fragment_reader.rotated_texts):
            self.page_notes.append(
                PageNote(
                    page_number,
                    "rotated text dropped: "
                    + ", ".join(
                        ConverterNote.quoted(text)
                        for text in fragment_reader.rotated_texts
                        if text
                    ),
                )
            )
        geometry = GeometryBuilder(
            self.structural_info.geometry_declaration(page_number)
        ).build(spans)
        self._page_geometries.add(
            page_number,
            geometry,
            self._line_aligner.align(page_text, geometry, page_number),
        )

    def _check_the_order_of_the_lines(self, page_number: int) -> None:
        """Rule ReadingOrderIsLineOrder (its trap inside a page), see
        docs/rules_configurable.md: the lines of the text go down the page."""
        aligned_page = self._page_geometries.get(page_number)
        if self._reading_order_rule is None or aligned_page is None:
            return
        tolerance = self.structural_info.geometry_declaration(
            page_number
        ).baseline_tolerance
        for message in self._reading_order_rule.order_violations_of_page(
            page_number, aligned_page, tolerance
        ):
            self._diagnostics.warn(message)

    def _read_page_text(self, page_number: int, original_page) -> str:
        """The text of the page, in the layout mode when pypdf can, with the tabs
        turned into spaces."""
        try:
            text = original_page.extract_text(extraction_mode="layout")
        except NotImplementedError:
            # Fallback for PDFs with filter arrays that pypdf can't handle
            # in layout mode
            text = original_page.extract_text()
            # Rule LayoutTextCarriesIndentationAndColumns (its trap), see
            # docs/rules_configurable.md
            if self._layout_rule is not None:
                self._diagnostics.warn(
                    self._layout_rule.contradicted_by_fallback(page_number)
                )
        # Normalize tabs to spaces (some PDFs have tabs instead of spaces)
        text = text.replace("\t", " ")
        return text

    def _normalize_page_text(self, text: str, page_number: int) -> str:
        """The text of the page folded to ASCII, its ellipses spelled the one way
        that keeps them within their sentence."""
        # Fold to ASCII (typographic quotes and dashes, diacritics...) and
        # spell the ellipses the one way that keeps them within their
        # sentence (". . ." would be cut into one sentence per dot by the
        # sentence tokenizer), see the class documentation.
        text = TextSanitizer.sanitize_characters(text, self._folding_rules)
        # Rule DiacriticsFoldToBaseLetters (its trap), see
        # docs/rules_configurable.md
        if self._diacritics_rule is not None:
            unfolded_characters = self._diacritics_rule.unfolded_characters(text)
            if unfolded_characters:
                self._diagnostics.warn(
                    self._diacritics_rule.message_for_unfolded_characters(
                        unfolded_characters, page_number
                    )
                )
        # Rule SpacedEllipsisIsAnEllipsis, see docs/rules_configurable.md
        if self._spaced_ellipsis_rule is not None:
            substitution_count = self._spaced_ellipsis_rule.substitution_count(text)
            if substitution_count:
                self._diagnostics.debug(
                    f"{substitution_count} spaced ellipsis(es) on page "
                    f"{page_number}"
                )
            text = self._spaced_ellipsis_rule.normalize(text)
        return text

    def extract_all(self) -> dict[int, str]:
        """
        Extract text from all pages.
        Returns a dict mapping page_number to extracted text.
        """
        extracted_texts = {}
        for page_number in range(self.structural_info.total_page_number):
            if self.structural_info.page_is_dropped(page_number):
                continue
            original_page = self.reader.pages[page_number]
            text = self._read_page_text(page_number, original_page)
            text = self._normalize_page_text(text, page_number)
            if self._page_geometries is not None:
                self._keep_geometry(page_number, original_page, text)
                self._check_the_order_of_the_lines(page_number)
                text = self._apply_geometry_rules(page_number, text)
            # lstrip is required before holds_new_chapter classification
            # It is delegated to the structural info because a book might
            # have to keep the indentation of the first line of a page (e.g.
            # a blockquote starting at the very top of a page).
            extracted_texts[page_number] = (
                self.structural_info.strip_page_text_leading_whitespace(text)
            )
            self.removed_first_line_indentations[page_number] = max(
                0,
                self._first_line_indentation(text)
                - self._first_line_indentation(extracted_texts[page_number]),
            )
        # Rule IllustrationRepeatingBodyIsDropped (its trap), see
        # docs/rules_configurable.md
        if self._illustration_rule is not None:
            dropped_pages, kept_repetitions = (
                self._illustration_rule.pages_repeating_the_body(extracted_texts)
            )
            for page_number in dropped_pages:
                self._diagnostics.debug(
                    f"Page {page_number} repeats the body: dropped."
                )
                self.structural_info.drop_page_repeating_the_body(page_number)
                del extracted_texts[page_number]
            for page_number, share in sorted(kept_repetitions.items()):
                self._diagnostics.warn(
                    f"Page {page_number} repeats {share:.0%} of its text in the "
                    f"other pages: it is not dropped."
                )
        return extracted_texts
