from dataclasses import dataclass
from enum import Enum


class ImplicitListRole(Enum):
    """The role of a paragraph with respect to the implicit lists."""

    NONE = "none"
    # The paragraph is an item of a list that the original document sets with
    # no list marker of markdown (see ImplicitListAnnotator).
    ITEM = "item"
    # The paragraph goes on with the item above it: a line of the item that the
    # original document indents (a hanging indent) was cut as a paragraph. The
    # ImplicitListItemArranger merges it into that item.
    CONTINUATION = "continuation"


@dataclass(frozen=True)
class ImplicitListPlacement:
    """The role of a paragraph, and what it needs to be written as an item of a
    markdown list."""

    role: ImplicitListRole = ImplicitListRole.NONE
    # 0 for an item of the outermost list
    depth: int = 0
    # The item follows another item (of the same list, or of the list that it
    # is nested in): no blank line between the two (a tight list).
    tight: bool = False
    # The marker written before the text of an item that has none (a list
    # declared by the book), empty for an item that bears its own marker.
    added_marker: str = ""
    # The column where the text of the item starts, the one that the lines
    # following a page marker, within the item, must be indented at.
    content_indentation: int = 0
    # The column of an html comment (e.g. a PageMarker) standing between this
    # item and the previous one: it belongs to the previous item, otherwise it
    # would end the list.
    comment_indentation: int = 0
    # How the marker of the item is written (see
    # ImplicitListMarkerBasedDeclaration.marker_form): a regular expression and its
    # replacement, applied once to the beginning of the text of the item
    marker_rewrite: tuple[str, str] | None = None
    # The item is lettered (see ImplicitListLetteredDeclaration): the list that
    # it is nested in, a numbered one, places it (see NumberedListAnnotator).
    lettered: bool = False
