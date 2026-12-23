"""Minimal concrete StructuralInfoBase and ConverterBase subclasses for tests."""

from pdf_to_markdown import (
    ConverterBase,
    Document,
    NameLessSinglePatternSplitter,
    SinglePatternSplitter,
    StructuralInfoBase,
)
from pdf_to_markdown.typo_rules import (
    CompleteHeadUppercaseTailStartsParagraph,
    LowercaseTailContinues,
    ReadingOrderIsLineOrder,
    UnpunctuatedHeadContinues,
)


class DeclaresTheMergeRules:
    """What a StructuralInfoBase declares for the paragraphs cut by a page break
    to be merged (without any rule, nothing merges: see
    ParagraphMerger._continues). Put it before StructuralInfoBase in the bases."""

    valid_rules = frozenset(
        {
            LowercaseTailContinues.name,
            UnpunctuatedHeadContinues.name,
            CompleteHeadUppercaseTailStartsParagraph.name,
            ReadingOrderIsLineOrder.name,
        }
    )


class FixtureStructuralInfo(StructuralInfoBase):
    """4-page fixture: pages 0 and 2 are chapter headings; 1 and 3 are body."""

    class chapter_splitter:
        """Simple splitter that relies entirely on static pages_info declarations."""

        def __init__(self, structural_info):
            self._structural_info = structural_info

        def holds_new_chapter(self, extracted_page) -> bool:
            return self._structural_info.holds_new_chapter(extracted_page.page_number)

        def get_chapter_name(self, extracted_page):
            return self._structural_info.get_chapter_name(extracted_page.page_number)

        def extract_chapter_name(self, extracted_page, chapter_name):
            # Strip the chapter heading characters from the page text so the
            # chapter page contributes no body-paragraph content.
            extracted_page.text = extracted_page.text.lstrip(chapter_name)

    level_names = ("Chapter",)
    level_splitters = (chapter_splitter,)

    @property
    def pages_info(self) -> dict:
        return {
            0: {"type": "chapter", "chapter_info": {"name": "Chapter One"}},
            2: {"type": "chapter", "chapter_info": {"name": "Chapter Two"}},
        }

    @property
    def total_page_number(self) -> int:
        return 4

    def lowest_level_to_paragraph_splitter(self):
        # Pattern "\n    " (newline + 4 spaces) marks paragraph boundaries in
        # the real books; the fixture body text never contains this sequence,
        # so each page becomes a single unbroken paragraph.
        return NameLessSinglePatternSplitter(r"\n    ")


class FixtureConverter(ConverterBase):
    """Concrete converter for the 4-page fixture PDF."""


def build_fixture_document(pdf_path: str) -> Document:
    """Run the full pipeline on the fixture PDF and return the Document."""
    document = Document("Fixture Document")
    structural_info = FixtureStructuralInfo()
    FixtureConverter(pdf_path, document, structural_info).get_document()
    return document


class TopLevelChapterFixtureStructuralInfo(FixtureStructuralInfo):
    """5-page fixture: pages 0 and 3 are top level chapter headings, the pages in
    between hold numbered sub-chapters ("1. Alpha" ...)."""

    @property
    def pages_info(self) -> dict:
        return {
            0: {"type": "chapter", "chapter_info": {"name": "Part One"}},
            3: {"type": "chapter", "chapter_info": {"name": "Part Two"}},
        }

    @property
    def total_page_number(self) -> int:
        return 5

    class sub_chapter_splitter(SinglePatternSplitter):
        def __init__(self):
            # A sub-chapter starts with e.g. "1. Alpha" followed by blank lines.
            SinglePatternSplitter.__init__(self, r"\d+\. [A-Za-z ]+\n+", r"[A-Za-z ]+")

    level_names = ("Chapter", "SubChapter")
    level_splitters = (FixtureStructuralInfo.chapter_splitter, sub_chapter_splitter)


class TopLevelChapterFixtureConverter(ConverterBase):
    """Concrete converter for the 5-page top level chapter fixture PDF."""


def build_top_level_chapter_fixture_document(pdf_path: str) -> Document:
    """Run the full pipeline on the top level chapter fixture PDF."""
    document = Document("Fixture Document")
    structural_info = TopLevelChapterFixtureStructuralInfo()
    TopLevelChapterFixtureConverter(pdf_path, document, structural_info).get_document()
    return document


class SectionFixtureStructuralInfo(TopLevelChapterFixtureStructuralInfo):
    """5-page fixture of three levels of chapters: page 0 is the part heading,
    the pages after it hold numbered chapters ("1. Alpha" ...) that hold
    sections ("Section Red" ...)."""

    @property
    def pages_info(self) -> dict:
        return {
            0: {"type": "chapter", "chapter_info": {"name": "Part One"}},
        }

    class section_splitter(SinglePatternSplitter):
        def __init__(self):
            # A section starts with e.g. "Section Red" followed by blank lines,
            # or ending the text of a page.
            SinglePatternSplitter.__init__(
                self,
                r"Section [A-Za-z]+(?:\n+|\Z)",
                r"(?<=Section )[A-Za-z]+",
            )

    level_names = ("Part", "Chapter", "Section")
    level_splitters = (
        FixtureStructuralInfo.chapter_splitter,
        TopLevelChapterFixtureStructuralInfo.sub_chapter_splitter,
        section_splitter,
    )


class SectionFixtureConverter(ConverterBase):
    """Concrete converter for the 5-page section fixture PDF."""


def build_section_fixture_document(pdf_path: str) -> Document:
    """Run the full pipeline on the section fixture PDF."""
    document = Document("Fixture Document")
    structural_info = SectionFixtureStructuralInfo()
    SectionFixtureConverter(pdf_path, document, structural_info).get_document()
    return document
