from .Errors import ConverterError
from .ImplicitListSpannedDeclaration import ImplicitListSpannedDeclaration


class ImplicitListDeclaration(ImplicitListSpannedDeclaration):
    """What the structural information of a book tells about one of its lists
    whose items bear no marker and that it does not enumerate.

    A list whose items start with a marker (a dash, a number followed by a
    parenthesis, see ImplicitListMarkerBasedDeclaration) is detected by that
    marker. A list that the original document sets without any marker (single
    lines, a schedule...) cannot be told from running text: the book declares it,
    from the beginning of its first item to the beginning of its last one, with
    the pages of the two (see ImplicitListEnumeratedDeclaration for a list whose
    items the book enumerates).

    Every paragraph from the one that starts with first_item_start, on the page
    start_page_number, to the one that starts with last_item_start, on the page
    end_page_number (both included), is an item.
    """

    def __init__(
        self,
        warning_message: str,
        start_page_number: int,
        first_item_start: str,
        end_page_number: int,
        last_item_start: str,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration (see ImplicitListDeclarationBase), e.g. when
            the list is not found.
        :param start_page_number: the page (index, as the keys of pages_info)
            of the first item.
        :param first_item_start: the beginning of the text of the first item,
            discriminating it among the paragraphs of its page.
        :param end_page_number: the page (index) of the last item, not before
            the one of the first item.
        :param last_item_start: the beginning of the text of the last item.
        """
        ImplicitListSpannedDeclaration.__init__(self, warning_message)
        if end_page_number < start_page_number:
            raise ConverterError(
                f"{warning_message}: this implicit list ends on page "
                f"{end_page_number}, before the page {start_page_number} where it "
                "starts."
            )
        self.start_page_number = start_page_number
        self.first_item_start = first_item_start
        self.end_page_number = end_page_number
        self.last_item_start = last_item_start

    def first_item_is_on(self, page_number: int) -> bool:
        return page_number == self.start_page_number

    def last_item_is_on(self, page_number: int) -> bool:
        return page_number == self.end_page_number

    def starts_an_item(self, text: str, page_number: int) -> bool:
        """It is the first item of the list, or it is on a page that the list goes
        over (it then starts with a capital: an item that a page break cuts goes
        on with a lowercase letter)."""
        if page_number == self.start_page_number:
            return text.startswith(self.first_item_start)
        return (
            self.start_page_number < page_number <= self.end_page_number
            and not text.lstrip()[:1].islower()
        )

    def ends_the_list(self, text: str, page_number: int) -> bool:
        return page_number == self.end_page_number and text.startswith(
            self.last_item_start
        )
