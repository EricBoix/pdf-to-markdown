from .ImplicitListMarkerBasedDeclaration import ImplicitListMarkerBasedDeclaration


class ImplicitListLetteredDeclaration(ImplicitListMarkerBasedDeclaration):
    """The pages where the items of the numbered lists hold a nested list lettered
    "a. ", "b. ", "c. "... (markdown has no lettered list).

    The lettered items are the paragraphs that start with a lowercase letter and
    a full stop. The lines of an item are cut in several paragraphs, one per
    printed line (a hanging indent): the ones that start with no marker go on
    with the item above them, as for a marker based declaration whose
    indented_lines is set. A numbered paragraph ends the lettered list.

    Each lettered list is written as a nested list of the numbered item above it
    (see NumberedListAnnotator), numbered from one ("a." is written "1."): the
    letters are a sequence of their own, so that the number that follows the
    letters ("3." after "a. b.") is taken for the next item of the outer list,
    not of the nested one.

    HEURISTIC. A paragraph on these pages that starts like a lettered item and
    follows an item of a numbered list is taken for one. Failure mode: a
    sentence cut at an abbreviation ("e. g. ") starts a paragraph of its own.
    """

    LETTER_MARKER = r"[a-z]\. "

    def __init__(
        self,
        warning_message: str,
        page_range: "tuple[int, int] | None" = None,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration (see ImplicitListDeclarationBase).
        :param page_range: the pages where the lettered lists are searched (see
            ImplicitListDeclarationBase). None: the whole document.
        """
        ImplicitListMarkerBasedDeclaration.__init__(
            self,
            warning_message,
            (self.LETTER_MARKER,),
            page_range,
            indented_lines=True,
        )
