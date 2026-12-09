from .Errors import ConverterError


class ImplicitListDeclarationBase:
    """What the declarations of the lists whose items the original document sets
    without the markers of markdown have in common (see StructuralInfoBase.
    implicit_list_declarations).

    The warning_message is purely the beginning of the warnings and of the errors
    about this declaration (e.g. "Unification process: the last item of this
    implicit list ... is not found"): it has no other effect on the conversion.

    The page_range, when given, limits the pages where the list is searched (and
    thus found): a paragraph on a page outside of it is not looked at.
    """

    def __init__(
        self,
        warning_message: str,
        page_range: "tuple[int, int] | None" = None,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration, nothing else.
        :param page_range: the first and the last page (indexes, as the keys of
            pages_info, both included) where the list is searched. None: the
            whole document.
        """
        if page_range is not None and page_range[1] < page_range[0]:
            raise ConverterError(
                f"{warning_message}: the page range of this implicit list ends on "
                f"page {page_range[1]}, before the page {page_range[0]} where it "
                "starts."
            )
        self.warning_message = warning_message
        self.page_range = page_range

    def covers(self, page_number: int) -> bool:
        """Whether the list is searched on the page."""
        if self.page_range is None:
            return True
        return self.page_range[0] <= page_number <= self.page_range[1]
