from abc import abstractmethod

from .TypoRule import TypoRule


class TypoRuleForDocument(TypoRule):
    """A rule that acts on the whole document, once it is built.

    The rules that the document holds are applied by DocumentBuilder.build_document
    as its last step, in the order in which they are registered, when the text of
    the paragraphs is final (the paragraphs spreading over two pages merged): a
    rule that needs the vocabulary of the whole book as evidence (see the rule
    of a book that repairs the words cut with a hyphen) acts here.
    """

    @abstractmethod
    def apply_to_document(self, document, diagnostics) -> None:
        """Act on the document (in place). The diagnostics (see
        DiagnosticsReporter) are where the rule reports what it decided."""
        ...
