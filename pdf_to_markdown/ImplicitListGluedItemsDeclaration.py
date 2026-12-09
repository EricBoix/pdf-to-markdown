from .ImplicitListEnumeratedDeclaration import ImplicitListEnumeratedDeclaration


class ImplicitListGluedItemsDeclaration(ImplicitListEnumeratedDeclaration):
    """An enumerated list (see ImplicitListEnumeratedDeclaration) whose items are
    glued in one paragraph: nothing but a larger gap separates them in the
    original document (no marker, no indentation), which the text extracted from
    the page does not show.

    The beginnings of the items tell where to cut: a sentence of a paragraph of
    the list that starts with one of them starts a paragraph of its own (see
    ImplicitListItemArranger). The paragraphs of the other declarations are never
    cut.

    HEURISTIC. Failure mode: a sentence inside an item that happens to start with
    the beginning of another item is cut from it. The beginnings are as long as
    needed to tell the items apart.
    """

    cuts_paragraphs = True
