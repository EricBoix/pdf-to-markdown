from .DiagnosticsReporter import DiagnosticsReporter
from .DocumentBuilder import DocumentBuilder
from .DocumentBreaker import DocumentBreaker


class ConverterBase(DocumentBuilder):
    """
    Class converting the original set of pages extracted from the pypdf::reader
    to a structured document. In order to realize its purpose the Converter
    needs to be manually provided with the structural information (extracted by
    a human reader) that must be promoted to the semantic structure (document,
    chapter, sub-chapter, paragraph...).
    """

    def __init__(
        self, pdf_filename, document, structural_info, maximum_line_length=None
    ) -> None:
        self.pdf_filename = pdf_filename
        diagnostics = DiagnosticsReporter()
        # Rule NumberedItemStartingAPageIsNotAContinuation, see
        # docs/rules_configurable.md
        document.settings.numbered_list_heuristics_enabled = (
            structural_info.rule_if_holds("NumberedItemStartingAPageIsNotAContinuation")
            is not None
        )
        # See ImplicitListAnnotator
        document.settings.implicit_list_declarations = (
            structural_info.implicit_list_declarations
        )
        # See LineWrapper (None: the lines of the paragraphs are never broken)
        document.settings.maximum_line_length = maximum_line_length
        DocumentBuilder.__init__(self, document, structural_info, diagnostics)
        # See ImplicitListAnnotator (the fonts of the lead words of the items)
        document.settings.page_fonts = self._page_fonts
        self.build_document()

    def break_document_into_chapters(self) -> None:
        document_breaker = DocumentBreaker(
            self.pdf_filename,
            self.document,
            self.structural_info,
            self._table_registry,
            self._page_fonts,
            diagnostics=self._diagnostics,
            page_top_lines=self._page_top_lines,
        )
        document_breaker.break_document_into_chapters()

    def get_document(self):
        return self.document
