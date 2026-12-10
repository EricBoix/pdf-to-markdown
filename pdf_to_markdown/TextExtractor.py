from .DiagnosticsReporter import DiagnosticsReporter
from .ImplicitListFontBasedDeclaration import ImplicitListFontBasedDeclaration
from .PageFontRegistry import PageFontRegistry
from .PageTopLinesRegistry import PageTopLinesRegistry
from .TextSanitizer import TextSanitizer
from .typo_rules import (
    SpacedEllipsisIsAnEllipsis,
    LayoutTextCarriesIndentationAndColumns,
    DiacriticsFoldToBaseLetters,
    IllustrationRepeatingBodyIsDropped,
    CaptionIsSetInACaptionFont,
    BoxIsATitledBlockInACaptionFont,
    TitleEndingAPageIsSetInATitleFont,
    FootnoteReferenceIsSetInASmallerSize,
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
        page_fonts: PageFontRegistry | None = None,
        page_top_lines: PageTopLinesRegistry | None = None,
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
        # The fonts of the pages are kept for the rules that look for blocks set in
        # a caption font (the text itself is left as it is: see FontBlockMarker)
        self._page_fonts = page_fonts
        self._fonts_are_needed = page_fonts is not None and (
            structural_info.rule_if_holds(CaptionIsSetInACaptionFont.name) is not None
            or structural_info.rule_if_holds(BoxIsATitledBlockInACaptionFont.name)
            is not None
            or structural_info.rule_if_holds(TitleEndingAPageIsSetInATitleFont.name)
            is not None
            or structural_info.rule_if_holds(FootnoteReferenceIsSetInASmallerSize.name)
            is not None
            or any(
                isinstance(declaration, ImplicitListFontBasedDeclaration)
                for declaration in structural_info.implicit_list_declarations
            )
        )
        # The top lines of the pages, with their indentation, for the rule
        # IndentedTailStartsParagraph (kept whether the document holds the rule or
        # not: the evidence of the rule is read on any document, see
        # RuleRecommendation)
        self._page_top_lines = page_top_lines
        # For each page, the number of whitespaces that were removed from the
        # indentation of its first line (see ExtractedPage).
        self.removed_first_line_indentations: dict[int, int] = {}

    @staticmethod
    def _first_line_indentation(text: str) -> int:
        for line in text.split("\n"):
            if line.strip():
                return len(line) - len(line.lstrip(" "))
        return 0

    def _keep_fonts(self, page_number: int, original_page) -> None:
        """Keeps in the registry of the fonts the fragments of the text of the page
        with the name of their font, folded the way the text of the page is."""
        fragments = []
        sizes = []

        def collect_fragment(fragment_text, _matrix, _text_matrix, font_dict, size):
            sizes.append(size)
            font_name = str(font_dict.get("/BaseFont")) if font_dict else None
            fragments.append(
                (
                    font_name,
                    TextSanitizer.sanitize_characters(
                        fragment_text.replace("\t", " "), self._folding_rules
                    ),
                )
            )

        try:
            original_page.extract_text(visitor_text=collect_fragment)
        except NotImplementedError:
            self._diagnostics.warn(
                f"The fonts of page {page_number} cannot be read: its captions and "
                f"boxes are left in the text."
            )
            return
        self._page_fonts.add(page_number, fragments, sizes)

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
            # Rules CaptionIsSetInACaptionFont, BoxIsATitledBlockInACaptionFont
            # and TitleEndingAPageIsSetInATitleFont, see
            # docs/rules_configurable.md
            if self._fonts_are_needed:
                self._keep_fonts(page_number, original_page)
            # Rule IndentedTailStartsParagraph, see docs/rules_configurable.md
            # The indentation of the first lines of the page is read before the
            # leading whitespace is stripped.
            if self._page_top_lines is not None:
                self._page_top_lines.add(page_number, text)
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
