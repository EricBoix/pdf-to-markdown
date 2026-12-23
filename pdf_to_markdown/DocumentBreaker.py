from pypdf import PdfReader

from dataclasses import dataclass, field

from .ChapterPages import ChapterPages
from .ConverterNote import ConverterNote
from .ExtractedPage import ExtractedPage
from .PageLayout import PageLayout
from .PageNote import PageNote
from .TableExtractor import TableExtractor
from .PageGeometryRegistry import PageGeometryRegistry
from .TableRegistry import TableRegistry
from .TextExtractor import TextExtractor
from .TextSanitizer import TextSanitizer
from .TypoFixer import TypoFixer
from .DiagnosticsReporter import DiagnosticsReporter
from .Errors import ConverterError
from .typo_rules import (
    IlluminatedLettering,
    RunningHeaderIsRemovedByPattern,
    KeyPointIsAPullQuote,
)


class DocumentBreaker:
    """
    Breaks a PDF document into chapters by iterating over pages.
    Handles PDF reading, text extraction, and chapter breaking (the chapters it
    finds are values, see ChapterPages: no document is built here).

    The tables cut out of the pages are kept in the given table registry, the
    geometry of the pages in the given page geometry registry.
    """

    def __init__(
        self,
        pdf_filename,
        structural_info,
        table_registry: TableRegistry,
        diagnostics: DiagnosticsReporter | None = None,
        page_geometries: PageGeometryRegistry | None = None,
    ) -> None:
        self.structural_info = structural_info
        self._diagnostics = DiagnosticsReporter.default_if_none(diagnostics)
        self.chapter_splitter = structural_info.get_chapter_splitter()
        self._header_rule = structural_info.rule_if_holds(
            RunningHeaderIsRemovedByPattern.name
        )
        self._key_point_rule = structural_info.rule_if_holds(KeyPointIsAPullQuote.name)
        self._illumination_rule = structural_info.rule_if_holds(
            IlluminatedLettering.name
        )
        # The rule (implicit) comes from the rule register of the structural
        # information
        self._name_rule = structural_info.rule_register.get(
            "UppercaseNameSplitAcrossLinesIsOneWord"
        )

        # Parse PDF and validate
        self.reader = PdfReader(pdf_filename)
        self._validate_all_pages()

        # Pre-extract all page texts
        text_extractor = TextExtractor(
            self.reader,
            structural_info,
            diagnostics=self._diagnostics,
            page_geometries=page_geometries,
        )
        self.extracted_texts = text_extractor.extract_all()
        self.removed_first_line_indentations = (
            text_extractor.removed_first_line_indentations
        )
        self.dropped_footnote_marks = text_extractor.dropped_footnote_marks
        self._extracted_page_notes = text_extractor.page_notes
        self._header_notes: list[PageNote] = []
        self.table_extractor = TableExtractor(
            structural_info, table_registry, diagnostics=self._diagnostics
        )
        self.typo_fixer = TypoFixer(self._diagnostics)

    def _validate_all_pages(self) -> None:
        """Perform all upfront page validation."""
        if len(self.reader.pages) != self.structural_info.total_page_number:
            raise ConverterError(
                f"Erroneous number of pages: was expecting "
                f"{self.structural_info.total_page_number} but got {len(self.reader.pages)}"
            )
        for page_number in range(self.structural_info.total_page_number):
            self._validate_page(page_number)

    def _validate_page(self, page_number) -> None:
        """Validate a single page."""
        self._validate_reader_page_coherence(page_number)
        self._validate_page_structure(page_number)

    def _validate_reader_page_coherence(self, page_number) -> None:
        """Validate reader page number matches expected."""
        original_reader_page = self.reader.pages[page_number]
        original_reader_page_number = self.reader.get_page_number(original_reader_page)
        if page_number != original_reader_page_number:
            self._diagnostics.warn(
                f"Python page number does not match pypdf::reader page number:\n"
                f"   - Python page number:  {page_number}\n"
                f"   - pypdf::reader page number: {original_reader_page_number}"
            )

    @property
    def page_notes(self) -> list[PageNote]:
        """What was dropped from the pages, as notes of the markdown: the running
        headers, then the rotated text (the header stands first on its page)."""
        return self._header_notes + self._extracted_page_notes

    def _validate_page_structure(self, page_number) -> None:
        """Validate page has required structural info.

        The declarations of all the pages are checked when the first page is
        asked for, see StructuralInfoBase.page_info."""
        self.structural_info.page_info(page_number)

    def _write_key_points_as_pull_quotes(self, extracted_page: ExtractedPage) -> None:
        """Rule KeyPointIsAPullQuote: the key point boxes of the page are written
        as pull quotes; a title that no box includes is reported."""
        key_point_pattern = self.structural_info.key_point_pattern
        key_point_title_pattern = self.structural_info.key_point_title_pattern
        if key_point_pattern is None or key_point_title_pattern is None:
            raise ConverterError(
                "The rule KeyPointIsAPullQuote holds but the structural "
                "information declares no key_point_pattern and "
                "key_point_title_pattern."
            )
        for title in self._key_point_rule.titles_without_a_box(
            extracted_page.text, key_point_pattern, key_point_title_pattern
        ):
            self._diagnostics.warn(
                f"KeyPointIsAPullQuote: the key point {title!r} of page "
                f"{extracted_page.page_number + 1} is not in a box that the "
                f"pattern recognizes."
            )
        extracted_page.text = self._key_point_rule.rewrite(
            extracted_page.text, key_point_pattern
        )

    def break_document_into_chapters(self) -> list[ChapterPages]:
        """The top level chapters of the document, each with the pages that
        constitute it, in order."""
        chapters: list[DocumentBreaker._OpenChapter] = []
        current_chapter = None
        # The page number of the page that opened the current chapter (the
        # page layout of a chapter is only known once its first page is added)
        current_chapter_page_number = None
        for page_number in range(0, self.structural_info.total_page_number):

            if self.structural_info.page_is_dropped(page_number):
                continue

            new_extracted_page = self._create_extracted_page(page_number)

            page_opens_a_chapter = self.chapter_splitter.holds_new_chapter(
                new_extracted_page
            )
            if not page_opens_a_chapter:
                # When the new extracted page is not the beginning of a chapter
                # we must still assert that the current_chapter was previously
                # encountered
                if not current_chapter:
                    # We didn't encounter a first chapter yet the first
                    # encountered page is not a page starting a chapter.
                    # Something went really wrong.
                    raise ConverterError(
                        f"Any chapter must start with...a chapter typed page.\nNote: we didn't encounter the first chapter yet.\nThis was the content of the extracted page: {new_extracted_page}"
                    )
            else:
                # This new extracted page is the one of a new chapter. We must
                # thus create it (a Chapter object) as such and define this new
                # Chapter as the current_chapter:
                current_chapter = self._open_chapter(new_extracted_page)
                chapters.append(current_chapter)
                current_chapter_page_number = new_extracted_page.page_number

            # We are back to the default flow of treatment
            # The page knows its chapter before its text is treated (the
            # sanitizing of a book may depend on it, e.g. to expect the header
            # of the page)
            new_extracted_page.chapter_name = current_chapter.name
            new_extracted_page.chapter_page_number = current_chapter_page_number
            self._treat_page_text(new_extracted_page, page_opens_a_chapter)
            current_chapter.pages.append(new_extracted_page)
        self.table_extractor.check_all_tables_closed()
        return [
            ChapterPages(
                chapter.name,
                chapter.label,
                chapter.pages[0].page_layout,
                tuple(chapter.pages),
            )
            for chapter in chapters
        ]

    def _repair_illumination(
        self, new_extracted_page: ExtractedPage, page_opens_a_chapter: bool
    ) -> None:
        """Put back the letter of the illumination of a page that declares one.
        A page that declares an illumination while the document does not hold
        the rule IlluminatedLettering is left as it is, and reported."""
        page_info = self.structural_info.page_info(new_extracted_page.page_number)
        if not page_info.illumination:
            return
        if self._illumination_rule is None:
            self._diagnostics.warn(
                f"IlluminatedLettering: the page "
                f"{new_extracted_page.page_number + 1} (index "
                f"{new_extracted_page.page_number}) declares an illumination "
                f"but the document does not hold the rule: the page is left "
                f"as it is."
            )
            return
        new_extracted_page.text = self._illumination_rule.repair(
            new_extracted_page.text,
            page_info.illumination_delimiter,
            self.chapter_splitter.separator_regex if page_opens_a_chapter else None,
            new_extracted_page.page_number,
        )

    def _create_extracted_page(self, page_number: int) -> ExtractedPage:
        ### Create a new extracted page:
        new_extracted_page_layout = PageLayout(
            self.structural_info.convert_to_logical_page_number(page_number),
            page_number,
        )
        new_extracted_page = ExtractedPage(
            page_number,
            new_extracted_page_layout,
            self.reader.pages[page_number],  # Original page
        )
        new_extracted_page.set_text(self.extracted_texts[page_number])
        new_extracted_page.removed_first_line_indentation = (
            self.removed_first_line_indentations.get(page_number, 0)
        )
        return new_extracted_page

    @dataclass
    class _OpenChapter:
        """A top level chapter whose pages are still being found."""

        name: str
        label: str
        pages: list[ExtractedPage] = field(default_factory=list)

    def _open_chapter(self, new_extracted_page: ExtractedPage) -> "_OpenChapter":
        """The new chapter that the given page opens."""
        new_chapter_name = self.chapter_splitter.get_chapter_name(new_extracted_page)
        if new_chapter_name is None:
            raise ConverterError(
                f"This looks like a new chapter yet it has no name.\nThis was the content of the extracted page: {new_extracted_page}"
            )

        # Rule UppercaseNameSplitAcrossLinesIsOneWord (its trap), see
        # docs/rules_implicit.md
        for word in self._name_rule.contradicted_by(new_chapter_name):
            self._diagnostics.warn(
                f"UppercaseNameSplitAcrossLinesIsOneWord glued {word!r}, "
                f"which is longer than any word of a title: "
                f"{new_chapter_name!r}."
            )
        sanitized_new_chapter_name = TextSanitizer.normalize_chapter_name(
            new_chapter_name,
            self._name_rule,
            self.structural_info.character_folding_rules(),
        )
        new_chapter = self._OpenChapter(
            sanitized_new_chapter_name, self.structural_info.level_names[0]
        )
        # Remove chapter name from page text
        self.chapter_splitter.extract_chapter_name(new_extracted_page, new_chapter_name)
        # The first line of the page text is not the first line of the
        # page anymore.
        new_extracted_page.removed_first_line_indentation = 0
        return new_chapter

    def _treat_page_text(
        self, new_extracted_page: ExtractedPage, page_opens_a_chapter: bool
    ) -> None:
        """Cut the tables out of the text of the page, then apply the rules and
        the sanitizing of the book to the running text."""
        # The tables are cut out first: the sanitizing and the typo fixing
        # of the book are meant for running text.
        self.table_extractor.extract_tables(new_extracted_page)
        # Rule RunningHeaderIsRemovedByPattern, see docs/rules_configurable.md
        # (a page that opens a chapter has no header)
        if self._header_rule is not None and not page_opens_a_chapter:
            header_pattern = self.structural_info.get_page_header(new_extracted_page)
            header = self._header_rule.header_of(
                new_extracted_page.text, header_pattern
            )
            new_extracted_page.text = self._header_rule.remove(
                new_extracted_page.text,
                header_pattern,
                new_extracted_page.page_number,
            )
            if header:
                self._header_notes.append(
                    PageNote(
                        new_extracted_page.page_number,
                        f"running header dropped: {ConverterNote.quoted(header)}",
                    )
                )
        # Rule KeyPointIsAPullQuote, see docs/rules_configurable.md
        if self._key_point_rule is not None:
            self._write_key_points_as_pull_quotes(new_extracted_page)
        # Rule IlluminatedLettering, see docs/rules_configurable.md
        self._repair_illumination(new_extracted_page, page_opens_a_chapter)
        self.structural_info.sanitize_page_text(new_extracted_page)
        typo_fixes = self.structural_info.page_info(
            new_extracted_page.page_number
        ).typo_fixes
        self.typo_fixer.fix(new_extracted_page, typo_fixes)
