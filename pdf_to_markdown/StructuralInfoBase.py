from abc import ABC, abstractmethod
from types import MappingProxyType
from typing import Mapping
from .Errors import ConverterError
from .GeometryDeclaration import GeometryDeclaration
from .GeometryDeclarations import GeometryDeclarations
from .ImplicitListDeclarationBase import ImplicitListDeclarationBase
from .PageInfo import PageInfo
from .TableDeclaration import TableDeclaration
from .typo_rules import (
    TypoRule,
    TypoRuleForCharacters,
    TypoRuleForDocument,
    TypoRuleForGeometry,
    TypoRuleRegister,
    TypoRuleStatus,
)


class StructuralInfoBase(ABC):
    """
    Base class for structural information about a PDF document.

    Subclasses must implement pages_info property returning a dict:
    {
        0: {                                # page number as key
            "type": "chapter",              # "chapter" or "generic"
            "chapter_info": {               # required for "chapter" type
                "name": "Preamble",
            },
        },
        1: {
            "type": "generic",
            "drop_page": True,              # optional flag to drop content
            "paragraph_fits_on_page": True, # optional: a paragraph ending
                                            # this page is not continued on
                                            # the next one
            "typo_and_fix": {               # optional: a typo of the pdf
                "typo": "teh",              # extraction (a regular
                "fix": "the",               # expression) and its fix; a list
            },                              # of such dictionaries is accepted
            "blockquote_fits_on_page": True,# optional: a blockquote ending
                                            # this page is not continued on
                                            # the next one
            "table_row_continues": True,    # optional: when a table continues
                                            # on this page, True forces the
                                            # merge of its last row of the
                                            # previous page with its first row
                                            # on this page, False forbids it
                                            # (absent: decided by heuristic)
            "illumination": True,           # optional: the page opens with an
                                            # illumination (a decorated first
                                            # letter), see the rule
                                            # IlluminatedLettering
            "illumination_delimiter": "Wwords",
                                            # optional, only with the key
                                            # above: the letter followed by the
                                            # text after it in the extracted
                                            # text, that locates the letter
            "no_new_chapter": True,         # optional: the page does not open
                                            # a chapter, whatever its text
                                            # looks like (e.g. a centered
                                            # sub-title followed by blank lines
                                            # is not a chapter title)
        },
    }

    The package reads this dictionary through page_info(), that checks it
    (see PageInfo): a key that is neither known to the package nor listed in
    EXTRA_PAGE_INFO_KEYS is an error. The derived classes remain free to read
    the dictionary directly for their own keys.
    """

    # Dictionary key constants
    KEY_TYPE = PageInfo.KEY_TYPE
    KEY_CHAPTER_INFO = PageInfo.KEY_CHAPTER_INFO
    KEY_NAME = PageInfo.KEY_NAME
    KEY_DROP_PAGE = PageInfo.KEY_DROP_PAGE
    KEY_TYPO_AND_FIX = PageInfo.KEY_TYPO_AND_FIX
    KEY_TYPO = PageInfo.KEY_TYPO
    KEY_FIX = PageInfo.KEY_FIX
    KEY_TABLE_ROW_CONTINUES = PageInfo.KEY_TABLE_ROW_CONTINUES
    KEY_NO_NEW_CHAPTER = PageInfo.KEY_NO_NEW_CHAPTER

    # The keys that a derived class declares in pages_info for its own use
    # (and reads itself), that the package must not take for typos.
    EXTRA_PAGE_INFO_KEYS: frozenset[str] = frozenset()

    # The rule configuration section of a document: the names of the
    # typographic rules (see typo_rules.TypoRule) that hold for the document, and
    # those that do not. A rule that is in neither set is unknown to the document
    # (see rule_status). Derived classes override them, a class attribute is
    # enough. An implicit rule (always true) is never declared.
    valid_rules: frozenset[str] = frozenset()
    rejected_rules: frozenset[str] = frozenset()

    # The letters carrying a diacritic that the rule DiacriticsFoldToBaseLetters
    # folds, when the document holds it: None for the default ones (see
    # DiacriticsFoldToBaseLetters.DEFAULT_FOLDINGS), a mapping for those a book
    # declares.
    diacritic_foldings: dict[str, str] | None = None

    # The fonts in which the book sets the captions of its pictures are its style
    # GeometryDeclaration.CAPTION (see geometry), that the rules
    # CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont look for.

    # A block of more lines than that, set in a caption font, is no caption but a
    # box of the page (rule BoxIsATitledBlockInACaptionFont).
    caption_maximum_lines: int = 9

    # The declarations that moved into the geometry of the book (see
    # GeometryDeclaration.styles), by the name that they had: a book that still
    # holds one is refused, since it would silently find nothing.
    OBSOLETE_SIZE_DECLARATIONS: dict[str, str] = {
        "caption_fonts": "the style GeometryDeclaration.CAPTION",
        "title_fonts": "the style GeometryDeclaration.TITLE",
        "title_fonts_in_tenths": "the style GeometryDeclaration.TITLE",
        "footnote_reference_sizes": "the style GeometryDeclaration.FOOTNOTE_REFERENCE",
        "footnote_reference_sizes_in_tenths": (
            "the style GeometryDeclaration.FOOTNOTE_REFERENCE"
        ),
    }

    # The whole numbers that the geometry layer compares with (see
    # GeometryDeclaration and docs/design_exact_geometry.md): the default of the
    # book, and the overrides of the pages or ranges of pages (a page number or
    # range(first, after_last) as the key, the fields that change as the value,
    # the others are inherited from the default). A derived class overrides
    # them, a class attribute is enough. The override of a single page may also
    # be declared with the other declarations of that page, under the key
    # "geometry_override" of pages_info (see PageInfo); a page is overridden in
    # one place only.
    geometry: GeometryDeclaration = GeometryDeclaration()
    geometry_overrides: Mapping[int | range, Mapping[str, object]] = MappingProxyType(
        {}
    )

    # The language of the book, as NLTK names it: its sentences are cut by the
    # tokenizer of that language (rule SentencesEndWhereTheEnglishTokenizerSaysSo).
    language: str = "english"

    # The key point boxes of the book, for the rule KeyPointIsAPullQuote: regular
    # expressions on the layout text of a page, applied line by line (multiline).
    # key_point_pattern describes a whole box with three groups (the title, the
    # second line of the title if any, the lines of the body);
    # key_point_title_pattern describes the title line alone (it lets the rule
    # report a box that was not recognized). None: the book has no such box.
    key_point_pattern: str | None = None
    key_point_title_pattern: str | None = None

    # The typographic rules that the book itself brings, instances of classes that
    # derive from TypoRule and live in the repository of the book: a convention so
    # specific to the book that the package has no use of it (e.g. the repair of
    # the illuminated initial of its chapters). They are registered with the rules
    # of the package, declared in valid_rules or rejected_rules the same way, and
    # acted on by the code of the book, which asks rule_if_holds. See
    # docs/rules_configurable.md.
    book_rules: tuple[TypoRule, ...] = ()

    # The levels of chapters of the book, from the one that stands right under the
    # document down to the one that holds the paragraphs (the depth of the
    # hierarchy of the book, e.g. ("Chapter",) for Document/Chapter/Paragraphs or
    # ("Chapter", "SubChapter") for Document/Chapter/SubChapter/Paragraphs). A
    # name is how the book calls its level: it is the label of the level in the
    # references of the document. A derived class overrides it, a class attribute
    # is enough.
    level_names: tuple[str, ...] = ("Chapter",)
    # One splitter (a class, instantiated without argument but for the first one,
    # that is the chapter_splitter) per entry of level_names: the splitter at
    # position i cuts a level of depth i (0 is the document) into its sublevels.
    # The level named last is cut into paragraphs by the
    # lowest_level_to_paragraph_splitter of the derived class. The derived class
    # lists its splitters (defined as inner classes) once they are defined.
    level_splitters: tuple = ()

    # --- Construction

    def __init__(self) -> None:
        # A StructuralInfo is configuration only: it is the same from one
        # conversion to the next and holds nothing that a conversion produces.
        # (The correspondance between a given page number and the chapter to
        # which that page belongs used to be held here, as a technical
        # variable. It now stands on the extracted page itself, see
        # ExtractedPage.chapter_name and ExtractedPage.chapter_page_number. The
        # tables cut out of the pages are kept by the converter.)
        # What follows are caches of values derived from the configuration,
        # built on demand:
        self._chapter_splitter_instance = None
        # See page_info()
        self._page_infos = None
        # The pages dropped by the rule IllustrationRepeatingBodyIsDropped, found
        # once the text of the pages is extracted
        self._pages_repeating_the_body: set[int] = set()
        self._check_obsolete_size_declarations()
        # The typographic rules, handed to the code that acts on them (the only
        # place where the register of the package is built)
        self.rule_register = TypoRuleRegister.default(
            self.diacritic_foldings,
            self.caption_maximum_lines,
            self.language,
            self.book_rules,
        )
        self._check_rule_declarations()
        # Checked at once: the geometry declarations of the book do not depend on
        # the pages. The pages declare theirs in pages_info, which a derived class
        # may only be able to answer once built: they are added at the first use.
        GeometryDeclarations(self.geometry, self.geometry_overrides)
        self._geometry_declarations_of_the_pages: GeometryDeclarations | None = None

    @property
    def _geometry_declarations(self) -> GeometryDeclarations:
        if self._geometry_declarations_of_the_pages is None:
            self._geometry_declarations_of_the_pages = GeometryDeclarations(
                self.geometry, self._geometry_overrides_of_the_book_and_its_pages()
            )
        return self._geometry_declarations_of_the_pages

    def _geometry_overrides_of_the_book_and_its_pages(
        self,
    ) -> dict[int | range, Mapping[str, object]]:
        """The overrides of the book (geometry_overrides) with those that the
        pages declare in pages_info; one page, or one range, is overridden in one
        place only."""
        overrides = dict(self.geometry_overrides)
        for page_number in self.pages_info:
            page_override = self.page_info(page_number).geometry_override
            if page_override is None:
                continue
            if page_number in overrides:
                raise ConverterError(
                    f"The geometry of page {page_number} is overridden both in "
                    f"geometry_overrides and in its own declaration of pages_info."
                )
            overrides[page_number] = page_override
        return overrides

    def _check_obsolete_size_declarations(self) -> None:
        for old_name, new_name in self.OBSOLETE_SIZE_DECLARATIONS.items():
            if hasattr(self, old_name):
                raise ConverterError(
                    f"{type(self).__name__} declares {old_name}, which is now "
                    f"declared in the geometry of the book (geometry, "
                    f"GeometryDeclaration.styles): {new_name}, as pairs (base font "
                    f"name or None, effective size in tenths of a point: 16.6 "
                    f"points is 166)."
                )

    # --- Geometry: what the document declares to the geometry layer

    def geometry_declares_style(self, style_name: str) -> bool:
        """Whether the geometry of the book, or of one of its pages, declares the
        style (see GeometryDeclaration.styles)."""
        return self._geometry_declarations.declares_style(style_name)

    def geometry_declares_raised_marks(self) -> bool:
        """Whether the geometry of the book, or of one of its pages, declares a
        size for the raised marks."""
        return self._geometry_declarations.declares_raised_marks()

    def geometry_declares_first_line_indent(self) -> bool:
        """Whether the geometry of the book, or of one of its pages, declares how
        far a first line sticks out to be indented."""
        return self._geometry_declarations.declares_first_line_indent()

    def geometry_declares_indentation_origin(self) -> bool:
        """Whether the geometry of the book, or of one of its pages, declares where
        the left margin of the text is."""
        return self._geometry_declarations.declares_indentation_origin()

    def geometry_declaration(self, page_number: int) -> GeometryDeclaration:
        """The geometry declaration that holds for a page: the default of the
        book, or the one that the overrides of the page make of it."""
        return self._geometry_declarations.for_page(page_number)

    # --- Rules: what the document declares about the typographic rules (see TypoRule)

    def rule_status(self, rule_name: str) -> TypoRuleStatus:
        """What the document declares about a typographic rule: HOLDS when the
        name is in valid_rules (an implicit rule always holds), DOES_NOT_HOLD
        when it is in rejected_rules, UNKNOWN otherwise.

        A name that is not the one of a rule is an error: it is a typo.
        """
        if not self.rule_register.get(rule_name).configurable:
            return TypoRuleStatus.HOLDS
        if rule_name in self.valid_rules:
            return TypoRuleStatus.HOLDS
        if rule_name in self.rejected_rules:
            return TypoRuleStatus.DOES_NOT_HOLD
        return TypoRuleStatus.UNKNOWN

    def rule_holds(self, rule_name: str) -> bool:
        return self.rule_status(rule_name) is TypoRuleStatus.HOLDS

    def rule_if_holds(self, rule_name: str) -> TypoRule | None:
        """The rule when the document holds it, None otherwise. This is how the
        code that acts on a rule gets it: the rules flow from the structural
        information (rule_register), the code never builds a register of its
        own."""
        if not self.rule_holds(rule_name):
            return None
        return self.rule_register.get(rule_name)

    def character_folding_rules(self) -> list[TypoRuleForCharacters]:
        """The rules folding characters (diacritics, symbols...) that the document
        holds, to give to TextSanitizer.sanitize_characters."""
        return [
            rule
            for rule in self.rule_register.character_rules()
            if self.rule_holds(rule.name)
        ]

    def document_rules(self) -> list[TypoRuleForDocument]:
        """The rules acting on the whole document that the document holds, to be
        applied once it is built (see DocumentBuilder.build_document)."""
        return [
            rule
            for rule in self.rule_register.document_rules()
            if self.rule_holds(rule.name)
        ]

    def geometry_rules(self) -> list[TypoRuleForGeometry]:
        """The rules rewriting the text of a page from its geometry that the
        document holds, to be applied by TextExtractor to each page."""
        return [
            rule
            for rule in self.rule_register.geometry_rules()
            if self.rule_holds(rule.name)
        ]

    def _check_rule_declarations(self) -> None:
        """Refuse a declaration naming no rule, an implicit rule, or a rule that
        is both valid and rejected."""
        for rule_name in self.valid_rules | self.rejected_rules:
            if not self.rule_register.get(rule_name).configurable:
                raise ConverterError(
                    f"The rule {rule_name} is implicit (always true): "
                    "a document does not declare it."
                )
        both = self.valid_rules & self.rejected_rules
        if both:
            raise ConverterError(
                f"The rules {sorted(both)} are declared both valid and rejected."
            )

    # --- Pages: what the document declares about its pages (see PageInfo)

    @property
    @abstractmethod
    def pages_info(self) -> dict:
        """Return dict mapping page numbers to their structural info."""
        ...

    @property
    @abstractmethod
    def total_page_number(self) -> int:
        """Return total number of pages in the PDF document."""
        ...

    def page_info(self, page_number) -> PageInfo:
        """The checked declaration of a page (see PageInfo).

        A page that pages_info does not declare gets the defaults. All the
        declarations are checked at the first call, hence a wrong declaration
        fails there whichever page is asked for.
        """
        if self._page_infos is None:
            self._page_infos = {
                declared_page_number: PageInfo.from_declaration(
                    declared_page_number, declaration, self.EXTRA_PAGE_INFO_KEYS
                )
                for declared_page_number, declaration in self.pages_info.items()
            }
        return self._page_infos.get(page_number, PageInfo())

    def get_table_row_continues(self, page_number) -> bool | None:
        """The declared decision about the row of a table cut by a page break.

        The page is the one on which the table continues. None when the
        decision is left to the heuristic of the TableExtractor.
        """
        return self.page_info(page_number).table_row_continues

    def page_is_dropped(self, page_number) -> bool:
        return (
            self.page_info(page_number).drop_page
            or page_number in self._pages_repeating_the_body
        )

    def pages_dropped_by_rules(self) -> list[int]:
        """The pages that a rule dropped, in the order of the document."""
        return sorted(self._pages_repeating_the_body)

    def drop_page_repeating_the_body(self, page_number: int) -> None:
        """Drops a page whose text repeats the body (rule
        IllustrationRepeatingBodyIsDropped): from then on the page is dropped as
        a page that the book flags with drop_page."""
        self._pages_repeating_the_body.add(page_number)

    def _page_is_skipped(self, page_number) -> bool:
        """
        The derived classes might overload this definition with their specific considerations.
        """
        return self.page_is_dropped(page_number)

    def get_chapter_info(self, chapter_page_number) -> dict:
        """The raw chapter_info declared by the page that opens a chapter (the
        page itself for a page that does open one, see ExtractedPage)."""
        return self.pages_info[chapter_page_number][self.KEY_CHAPTER_INFO]

    def get_chapter_name(self, chapter_page_number) -> str | None:
        """The name declared by the page that opens a chapter."""
        return self.page_info(chapter_page_number).chapter_name

    def forbids_new_chapter(self, page_number) -> bool:
        """Whether the page is declared not to open a chapter (see
        ChapterSplitter.holds_new_chapter), whatever its text looks like."""
        return self.page_info(page_number).no_new_chapter

    def holds_new_chapter(self, page_number) -> bool:
        return self.page_info(page_number).is_chapter

    def get_page_number_finishing_last_paragraph(self, page_number) -> int:
        """
        A page that is followed by one (or many) skipped pages will need to skip such pages in order to retrieve the end of its last paragraph.
        Return the page number of the first page that holds the content of the end of the paragraph.
        """
        next_page_number = page_number + 1
        while self._page_is_skipped(next_page_number):
            next_page_number += 1
        return next_page_number

    def convert_to_logical_page_number(self, page_number) -> str:
        """
        Some pdf books (generally also available in paper form) propose an
        ad-hoc page numbering scheme (think e.g. of roman numbering based page numbers or starting the numbering after the pages holding the editor's
        notes). There is thus a correspondance between the page number at the
        pdf language level (that always exists) and the optional editor's page numbering.
        Parameters
        ----------
        page_number : int
            the page number at the PDF level
        Returns
        -------
        the page number (as string) as printed on the page (editor's choice)
        """
        return str(page_number)

    # --- Content: the sections, tables and lists that the document declares

    @property
    def dropped_sections(self) -> list[str]:
        """Titles of the sections (at any depth) to drop from the document.

        Derived classes override this (a class attribute list is enough) with
        the normalized titles, as produced by
        TextSanitizer.normalize_chapter_name. The default drops nothing.
        """
        return []

    def is_section_dropped(self, section_name: str) -> bool:
        """Whether a section designated by its normalized title must be dropped.

        The comparison ignores the case.
        """
        folded_name = section_name.casefold()
        return any(
            folded_name == dropped_section.casefold()
            for dropped_section in self.dropped_sections
        )

    @property
    def table_declarations(self) -> list[TableDeclaration]:
        """The tables of the document (see TableDeclaration).

        Derived classes override this with the declarations of their tables.
        The default declares none, in which case the tables (if any) are left
        in the running text.
        """
        return []

    @property
    def implicit_list_declarations(self) -> list[ImplicitListDeclarationBase]:
        """The lists of the document that the original document sets without the
        markers of markdown: ImplicitListDeclaration (a list from its first to
        its last item), ImplicitListEnumeratedDeclaration (a list whose items
        the book enumerates), ImplicitListGluedItemsDeclaration (an enumerated
        list whose items are glued in a paragraph), ImplicitListFontBasedDeclaration
        (a list whose lead words are set in a font) and
        ImplicitListMarkerBasedDeclaration (items that start with a marker).

        Derived classes override this with the declarations of their lists. The
        default declares none, in which case the lists (if any) are left as
        paragraphs.
        """
        return []

    # --- Levels: the hierarchy of the document and the splitters that cut it

    def check_level_declarations(self) -> None:
        """Refuse a hierarchy that has no level, or whose number of splitters
        differs from its number of levels. Only a conversion needs the levels:
        it is checked when a document is built (see DocumentBuilder), not when
        the structural information is created (e.g. to list its rules)."""
        if not self.level_names:
            raise ConverterError("The level_names of the document are empty.")
        if len(self.level_splitters) != len(self.level_names):
            raise ConverterError(
                f"The document declares {len(self.level_names)} levels "
                f"({list(self.level_names)}) but {len(self.level_splitters)} "
                "level splitters."
            )

    def level_splitter(self, depth: int):
        """The splitter that cuts a level of the given depth (1 is the level that
        stands right under the document) into its sublevels: the splitter of the
        level that follows, or the one of the paragraphs for the last level."""
        if depth == len(self.level_names):
            return self.lowest_level_to_paragraph_splitter()
        return self.level_splitters[depth]()

    def get_chapter_splitter(self):
        """Get or create the chapter splitter for this document.

        Each derived StructuralInfo defines a chapter_splitter inner class.
        """
        if self._chapter_splitter_instance is None:
            self._chapter_splitter_instance = self.chapter_splitter(self)
        return self._chapter_splitter_instance

    # --- Extraction hooks: what a derived class may redefine for the text of a page

    def get_page_header(self, extracted_page) -> str:
        """The running header of the page, as a regular expression: what the rule
        RunningHeaderIsRemovedByPattern removes from the beginning of the text of
        a page that does not open a chapter. The default is no header (the empty
        pattern). A derived class that holds the rule overrides it."""
        return ""

    def sanitize_page_text(self, extracted_page) -> None:
        """Sanitize page text. Override in derived classes for book-specific sanitization."""
        pass

    def strip_page_text_leading_whitespace(self, page_text: str) -> str:
        """Remove the leading whitespace of the text extracted from a page.

        The default removes all of it. A derived class that must keep the
        indentation of the first line of a page (e.g. when a blockquote starts
        at the very top of a page and is recognized by its indentation) can
        override this method. Note that the chapter detection of the text
        extracted from a page (holds_new_chapter, extract_chapter_name) assumes
        text without leading whitespace.
        """
        return page_text.lstrip()
