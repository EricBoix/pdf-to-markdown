import re

from .Errors import ConverterError
from .ImplicitListDeclarationBase import ImplicitListDeclarationBase


class ImplicitListMarkerBasedDeclaration(ImplicitListDeclarationBase):
    """The markers that start the items of lists of the book (e.g. r"- " for the
    bullet that the book folds to a dash, r"\\d+\\) " for the items numbered with a
    parenthesis).

    A paragraph that starts with one of them is an item of a list, written as an
    item of a tight markdown list (see ImplicitListAnnotator). The marker is part
    of the text of the item and is written as it is, preceded by the bullet of a
    markdown list unless it is a marker of markdown already (a dash, a number
    and a parenthesis): "(A) text" is written "- (A) text".

    What bounds the list depends on the indented_lines argument:

    - not indented_lines (the default): each paragraph that starts with a marker
      is an item, the paragraphs that follow are not part of it.
    - indented_lines: the items are cut in several paragraphs, one per printed
      line (the lines that follow the label are indented, a hanging indent). The
      paragraphs that the original document sets as one printed line each (see
      Paragraph.is_one_printed_line) follow one another: such a run is a list
      from its first paragraph that starts with a marker. The paragraphs of the
      run that start with no marker go on with the item above them.

    A marker that the readers of markdown do not all know as one (a number and a
    parenthesis: "1) text" is a list for CommonMark and not for pandoc) can be
    written in another form, with marker_form: "1) text" is then written
    "1. text". The text of the item in the model is not changed.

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
        indented_lines: bool = False,
        marker_form: "tuple[str, str] | None" = None,
    ) -> None:
        """
        :param warning_message: the beginning of the warnings and of the errors
            about this declaration (see ImplicitListDeclarationBase).
        :param marker_patterns: the markers, as regular expressions matched at
            the beginning of a paragraph.
        :param page_range: the pages where the list is searched (see
            ImplicitListDeclarationBase).
        :param indented_lines: whether the lines of an item that follow its label
            are all indented, one paragraph per printed line (see above).
        :param marker_form: how the marker is written in the markdown, as a regular
            expression and its replacement (see re.sub), applied once to the
            beginning of the text of an item, e.g. (r"(\\d+)\\) ", r"\\1. ") to write
            the items numbered with a parenthesis as items numbered with a full
            stop. It must give a marker of markdown of the same width.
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
        self.indented_lines = indented_lines
        self.marker_form = None
        if marker_form is not None:
            try:
                re.compile(marker_form[0])
            except re.error as error:
                raise ConverterError(
                    f"{warning_message}: the form of the marker of this implicit list "
                    f"is no regular expression ({error})."
                ) from error
            self.marker_form = (marker_form[0], marker_form[1])

    def marker_rewrite_of(self, text: str) -> "tuple[str, str] | None":
        """The form in which the marker that starts a text is written (see
        marker_form), None when the text starts with no marker or the declaration
        gives it no other form."""
        if self.marker_form is None or not self.marker_width(text):
            return None
        return self.marker_form if re.match(self.marker_form[0], text) else None

    def marker_width(self, text: str) -> int:
        """The width of the marker that starts a text, 0 when it has none."""
        for marker in self.markers:
            match = marker.match(text)
            if match:
                return match.end()
        return 0
