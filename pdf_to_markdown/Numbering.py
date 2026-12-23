from .Model import (
    ChapterLevel,
    DocumentHierarchicalLevel,
    Paragraph,
    Referenced,
    Table,
)
from .PositionalReference import PositionalReference


class Numbering:
    """Gives each element of a document its positional reference (see
    PositionalReference): the position of each one among the elements of its kind
    that the level holding it holds, starting at 1.

    The counters are per kind: the sub-chapters of a level are numbered among
    themselves, its paragraphs and its tables share one counter (its leaves), the
    sentences of a paragraph are numbered within it. The blockquotes, boxes and
    captions are paragraphs. The comments of the pages are no element of the
    document (see PagePlan): they take no number.

    It is one pass, run once the document is final: the passes of the
    construction add, merge, move and drop elements, and nothing reads a
    reference before the end. It is a function of the final tree: it reads the
    holder and the position, never a reference that was set earlier.
    """

    @classmethod
    def apply(cls, level: DocumentHierarchicalLevel) -> None:
        """Number the sublevels of the level, then those of each of them: the
        chapters of a document, the paragraphs and sub-chapters of a chapter, the
        sentences of a paragraph. The level itself is the document unless it has a
        reference already (a chapter numbered on its own keeps its own)."""
        if level.reference is None:
            level.reference = PositionalReference()
        base = level.reference
        levels = leaves = sentences = 0
        for sublevel in level.get_sublevels() or []:
            if isinstance(sublevel, ChapterLevel):
                levels += 1
                sublevel.reference = base.level(levels)
                cls.apply(sublevel)
            elif isinstance(sublevel, (Paragraph, Table)):
                leaves += 1
                sublevel.reference = base.leaf(leaves)
                if isinstance(sublevel, Paragraph):
                    cls.apply(sublevel)
            elif isinstance(sublevel, Referenced):
                # A sentence
                sentences += 1
                sublevel.reference = base.sentence_of(sentences)
