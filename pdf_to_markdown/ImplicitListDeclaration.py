from .Errors import ConverterError


class ImplicitListDeclaration:
    """What the structural information of a book tells about one of its lists
    whose items bear no marker.

    A list whose items start with a marker (a dash, a number followed by a
    parenthesis, see StructuralInfoBase.list_item_marker_patterns) is detected
    by that marker. A list that the original document sets without any marker
    (single lines, a schedule...) cannot be told from running text: the book
    declares it, from the first to the last of its items.

    The span of the list is made of the paragraphs from the one that starts
    with start_text, on the page start_page_number, to the one that starts with
    end_text, on the page end_page_number (both included): each of them is an
    item, whatever the pages the span goes over. A list that lies within the
    span of another one is a nested list: the depth of an item is the number of
    spans that hold it, minus one.
    """

    def __init__(
        self,
        name: str,
        start_page_number: int,
        start_text: str,
        end_page_number: int,
        end_text: str,
    ) -> None:
        """
        :param name: identifies the list (reported when it is not found).
        :param start_page_number: the page (index, as the keys of pages_info)
            of the first item.
        :param start_text: the beginning of the text of the first item,
            discriminating it among the paragraphs of its page.
        :param end_page_number: the page (index) of the last item, not before
            the one of the first item.
        :param end_text: the beginning of the text of the last item.
        """
        if end_page_number < start_page_number:
            raise ConverterError(
                f"The implicit list {name!r} ends on page {end_page_number}, "
                f"before the page {start_page_number} where it starts."
            )
        self.name = name
        self.start_page_number = start_page_number
        self.start_text = start_text
        self.end_page_number = end_page_number
        self.end_text = end_text
