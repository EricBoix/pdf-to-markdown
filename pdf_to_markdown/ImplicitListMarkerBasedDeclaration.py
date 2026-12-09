import re

from .Errors import ConverterError
from .ImplicitListDeclarationBase import ImplicitListDeclarationBase


class ImplicitListMarkerBasedDeclaration(ImplicitListDeclarationBase):
    """The markers that start the items of lists of the book (e.g. r"- " for the
    bullet that the book folds to a dash, r"\\d+\\) " for the items numbered with a
    parenthesis).

    A paragraph that starts with one of them is an item of a list, written as an
    item of a tight markdown list (see ImplicitListAnnotator). The marker is part
    of the text of the item and is written as it is.

    HEURISTIC. A paragraph that starts with a marker is an item whatever the
    item that precedes it. Failure mode: a paragraph that merely starts with a
    hyphen (a bullet and a hyphen are folded to the same character) is written
    as an item.
    """

    def __init__(
        self,
        warning_message: str,
        marker_patterns: "tuple[str, ...] | list",
        page_range: "tuple[int, int] | None" = None,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration (see ImplicitListDeclarationBase).
        :param marker_patterns: the markers, as regular expressions matched at
            the beginning of a paragraph.
        :param page_range: the pages where the list is searched (see
            ImplicitListDeclarationBase).
        """
        ImplicitListDeclarationBase.__init__(self, warning_message, page_range)
        if not marker_patterns:
            raise ConverterError(
                f"{warning_message}: this implicit list declares no marker for its "
                "items."
            )
        try:
            self.markers = [re.compile(pattern) for pattern in marker_patterns]
        except re.error as error:
            raise ConverterError(
                f"{warning_message}: a marker of this implicit list is no regular "
                f"expression ({error})."
            ) from error
        self.marker_patterns = tuple(marker_patterns)
