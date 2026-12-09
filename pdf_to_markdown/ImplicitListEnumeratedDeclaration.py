from .Errors import ConverterError
from .ImplicitListSpannedDeclaration import ImplicitListSpannedDeclaration


class ImplicitListEnumeratedDeclaration(ImplicitListSpannedDeclaration):
    """A list whose items the book enumerates: the beginnings of their text, in
    reading order, each one telling its item apart from the rest of the text.

    The first of them starts the list and the last one starts its last item (see
    ImplicitListSpannedDeclaration). A paragraph of the list that starts with
    none of them goes on with the item above it, whatever its first letter.

    HEURISTIC. The first item is looked for in the pages of the page_range, then
    the last one after it. Failure mode: a beginning that is also the beginning
    of a paragraph of running text in these pages.
    """

    def __init__(
        self,
        warning_message: str,
        item_start_texts: "tuple[str, ...] | list",
        page_range: "tuple[int, int] | None" = None,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration (see ImplicitListDeclarationBase).
        :param item_start_texts: the beginnings of the text of the items, in
            reading order, each one given once.
        :param page_range: the pages where the list is searched (see
            ImplicitListDeclarationBase).
        """
        ImplicitListSpannedDeclaration.__init__(self, warning_message, page_range)
        if not item_start_texts:
            raise ConverterError(
                f"{warning_message}: this implicit list declares no beginning for "
                "its items."
            )
        if len(set(item_start_texts)) != len(item_start_texts):
            raise ConverterError(
                f"{warning_message}: the beginnings of the items of this implicit "
                "list are not all different."
            )
        self.item_start_texts = tuple(item_start_texts)
        self.first_item_start = self.item_start_texts[0]
        self.last_item_start = self.item_start_texts[-1]

    def first_item_is_on(self, page_number: int) -> bool:
        return self.covers(page_number)

    def last_item_is_on(self, page_number: int) -> bool:
        return self.covers(page_number)

    def starts_an_item(self, text: str, page_number: int) -> bool:
        return self.covers(page_number) and text.startswith(self.item_start_texts)

    def ends_the_list(self, text: str, page_number: int) -> bool:
        return self.covers(page_number) and text.startswith(self.last_item_start)
