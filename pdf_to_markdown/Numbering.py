from .Model import DocumentHierarchicalLevel


class Numbering:
    """Numbers the elements of a document: the position of each one among the
    elements of the level that holds it, starting at 1 (see Numbered).

    It is one pass, run once the document is final: the passes of the
    construction add, merge, move and drop elements, and nothing reads a number
    before the end (the references for human consumption of Traces, and the
    tests, are the only readers). A page break is no element: it takes no number
    and does not shift the ones of the elements (see
    DocumentHierarchicalLevel.renumber_sublevels).
    """

    @classmethod
    def apply(cls, level: DocumentHierarchicalLevel) -> None:
        """Number the sublevels of the level, then those of each of them: the
        chapters of a document, the paragraphs of a chapter, the sentences of a
        paragraph."""
        level.renumber_sublevels()
        for sublevel in level.get_sublevels() or []:
            if isinstance(sublevel, DocumentHierarchicalLevel):
                cls.apply(sublevel)
