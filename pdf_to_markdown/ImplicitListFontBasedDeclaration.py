from .Errors import ConverterError
from .ImplicitListDeclarationBase import ImplicitListDeclarationBase


class ImplicitListFontBasedDeclaration(ImplicitListDeclarationBase):
    """A list whose items start with a lead word set in a font of its own (e.g.
    a bold "Goal:").

    In the list an item is a paragraph that starts with a lead word, the others
    go on with the item above them. What bounds the list depends on the
    indented_lines argument:

    - indented_lines (the default): the lines of the list are all indented (a
      hanging indent). The paragraphs that the original document sets as one
      printed line each (see Paragraph.is_one_printed_line) follow one another:
      such a run is a list from its first paragraph that starts with a lead word.
      The first line of a paragraph of running text is indented too, but its
      other lines are not. Two lists on a page are two runs, told apart by the
      running text between them.
    - not indented_lines: the indentation of the lines does not show in the text
      (the list is the leftmost text of its pages). The list goes from the first
      paragraph that starts with a lead word to the last one in the pages of
      the page_range. Items that are glued in one paragraph are cut: a sentence
      that starts with a lead word starts a paragraph of its own (see
      ImplicitListItemArranger).

    HEURISTIC. The lead words are looked for among the fragments of the page that
    are set in the fonts, not at the place of the paragraph. Failure mode: a run
    of one-line paragraphs of running text that starts with a lead word; a
    paragraph or a sentence of running text that starts with a term set in the
    font. Use the page_range to keep the font from setting other things in the
    pages that are searched.
    """

    def __init__(
        self,
        warning_message: str,
        item_start_styles: "tuple[str, ...] | list",
        page_range: "tuple[int, int] | None" = None,
        indented_lines: bool = True,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration (see ImplicitListDeclarationBase).
        :param item_start_styles: the names of the styles of the geometry of the
            book (GeometryDeclaration.styles) in which the lead words of the items
            are set.
        :param page_range: the pages where the list is searched (see
            ImplicitListDeclarationBase).
        :param indented_lines: whether the lines of the list are all indented in
            the text of the pages (see above).
        """
        ImplicitListDeclarationBase.__init__(self, warning_message, page_range)
        if not item_start_styles:
            raise ConverterError(
                f"{warning_message}: this implicit list declares no style for the "
                "lead words of its items."
            )
        self.item_start_styles = tuple(item_start_styles)
        self.indented_lines = indented_lines
