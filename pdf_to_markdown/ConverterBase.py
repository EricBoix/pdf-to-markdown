from .DiagnosticsReporter import DiagnosticsReporter
from .DocumentBuilder import DocumentBuilder
from .typo_rules import (
    NumberedItemStartingAPageIsNotAContinuation,
)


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
        diagnostics = DiagnosticsReporter()
        # Rule NumberedItemStartingAPageIsNotAContinuation, see
        # docs/rules_configurable.md
        document.settings.numbered_list_heuristics_enabled = (
            structural_info.rule_if_holds(
                NumberedItemStartingAPageIsNotAContinuation.name
            )
            is not None
        )
        # See ImplicitListAnnotator
        document.settings.implicit_list_declarations = (
            structural_info.implicit_list_declarations
        )
        # See LineWrapper (None: the lines of the paragraphs are never broken)
        document.settings.maximum_line_length = maximum_line_length
        DocumentBuilder.__init__(
            self, pdf_filename, document, structural_info, diagnostics
        )
        # See ImplicitListAnnotator (the fonts of the lead words of the items)
        document.settings.page_geometries = self._page_geometries
        self.build_document()

    def get_document(self):
        return self.document
