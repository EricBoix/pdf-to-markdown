from abc import abstractmethod

from ..DiagnosticsReporter import DiagnosticsReporter
from ..Flow import Flow
from .TypoRule import TypoRule


class TypoRuleForDocument(TypoRule):
    """A rule that acts on the whole document, once it is built.

    The rules that the document holds are applied by DocumentBuilder.build_document
    to the flow of blocks (see Flow), once the passes that reshape it are done, in
    the order in which they are registered, when the text of the paragraphs is
    final (the paragraphs spreading over two pages merged): a rule that needs the
    vocabulary of the whole book as evidence (see the rule of a book that repairs
    the words cut with a hyphen) acts here.
    """

    @abstractmethod
    def apply_to_flow(self, flow: Flow, diagnostics: DiagnosticsReporter) -> Flow:
        """The flow once the rule acted on it (the flow given is left as it is).
        The diagnostics (see DiagnosticsReporter) are where the rule reports what
        it decided."""
        ...
