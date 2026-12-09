from abc import ABC, abstractmethod

from .ImplicitListDeclarationBase import ImplicitListDeclarationBase


class ImplicitListSpannedDeclaration(ImplicitListDeclarationBase, ABC):
    """A list that is made of the paragraphs from its first item to its last one
    (both included): each of them is an item, whatever the pages the list goes
    over. A list that lies within the span of another one is a nested list: the
    depth of an item is the number of spans that hold it, minus one.

    What the derived classes tell is where the list starts and ends: the
    beginning of the text of its first item, first_item_start, and of its last
    item, last_item_start (the item goes on for as long as its paragraph, and for
    the paragraphs that continue it, see ImplicitListAnnotator).
    """

    # The beginning of the text of the first and of the last item
    first_item_start: str
    last_item_start: str
    # The beginnings of the text of the items, when the declaration lists them:
    # a paragraph of the span that starts with none of them goes on with the
    # item above it, whatever its first letter. None listed: a paragraph of the
    # span is an item, unless it starts with a lowercase letter (it then goes on
    # with the item above it).
    item_start_texts: tuple[str, ...] = ()
    # Whether the items are glued in paragraphs that are to be cut (see
    # ImplicitListItemArranger)
    cuts_paragraphs: bool = False

    @abstractmethod
    def first_item_is_on(self, page_number: int) -> bool:
        """Whether the first item may be on the page."""

    @abstractmethod
    def last_item_is_on(self, page_number: int) -> bool:
        """Whether the last item may be on the page."""

    @abstractmethod
    def starts_an_item(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that starts a page is the first line of an item
        of the list, and thus no continuation of the paragraph above it."""

    @abstractmethod
    def ends_the_list(self, text: str, page_number: int) -> bool:
        """Whether a paragraph that ends a page is the last item of the list:
        what starts the next page does not continue it (unless it goes on with a
        lowercase letter, as an item that the page break cuts)."""
