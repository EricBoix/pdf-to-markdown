import re

from ..Errors import ConverterError
from .TypoRule import TypoRule


class RunningHeaderIsRemovedByPattern(TypoRule):
    """The running header printed at the top of each page (the title of the book or
    of the chapter, the page number...) is no text of the page: it is removed.

    The header is the pattern, a regular expression, that the book declares for
    each page (StructuralInfoBase.get_page_header; an empty pattern: the page has
    no header). The pattern is looked for at the very beginning of the page text
    and nowhere else: an unanchored removal would also strip, for instance, every
    "x" of the body when the header is the page number "x". The whitespace that
    may follow the header is removed with it. A page that opens a chapter has no
    header: the chapter name was taken out of its text.

    Action site: DocumentBreaker.break_document_into_chapters, which asks the
    rule for each page that does not open a chapter, right before the sanitizing
    of the book.
    Trap: a header that is not found at the beginning of the page text stops the
    conversion, naming the page, the pattern and what the text starts with.
    """

    @staticmethod
    def header_of(page_text: str, header_pattern: str) -> str:
        """The header that `remove` takes from the page, empty when the page has
        none."""
        match = re.match("^" + header_pattern, page_text)
        return match.group(0) if match else ""

    def remove(self, page_text: str, header_pattern: str, page_number: int) -> str:
        """The text of the page without its header, and without the whitespace
        before what follows."""
        if not re.match("^" + header_pattern, page_text):
            raise ConverterError(
                f"RunningHeaderIsRemovedByPattern: the header {header_pattern!r} "
                f"is not found at the beginning of the page {page_number + 1} "
                f"(index {page_number}), which starts with {page_text[:100]!r}."
            )
        return re.sub("^" + header_pattern, "", page_text, count=1).lstrip()
