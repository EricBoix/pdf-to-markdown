from .Model import ChapterLevel, Paragraph, Sentence, Table


class ReferenceFormatter:
    """What the debugging printers (see Traces) say of where an element stands, for
    a reader: the one description of an element, whatever its kind. It is made of
    the positional reference of the element (see PositionalReference), the names
    of the levels that hold it and its page (the provenance, next to the reference,
    never part of it). Nothing here defines, counts or parses a reference.
    """

    @classmethod
    def describe(cls, element) -> str:
        """For example: Source document: The Book, Chapter 'One', SubChapter
        'Alpha', paragraph, sentence [3.2:5.1] (page iv, pdf page 3)."""
        parts = [f"Source document: {element.hierarchical_toplevel.get_title()}"]
        parts.extend(cls._names_of_the_levels(element))
        if isinstance(element, (Paragraph, Table, Sentence)):
            parts.append(cls._kind_of(element))
        reference = (
            f"[{element.reference.text}]" if element.reference else "[unnumbered]"
        )
        return f"{', '.join(parts)} {reference} ({cls._page_of(element)})"

    @staticmethod
    def _names_of_the_levels(element) -> list[str]:
        """The label and the name of each level that holds the element, the
        chapter first (and the element itself when it is a level)."""
        levels = []
        level = element if isinstance(element, ChapterLevel) else None
        level = level or element.owning_hierarchical_level
        while level is not None:
            if isinstance(level, ChapterLevel):
                levels.append(f"{level.label} {level.name!r}")
            level = level.owning_hierarchical_level
        return list(reversed(levels))

    @staticmethod
    def _kind_of(element) -> str:
        if isinstance(element, Table):
            return f"table {element.name!r}"
        return "sentence" if isinstance(element, Sentence) else "paragraph"

    @staticmethod
    def _page_of(element) -> str:
        layout = element.page_layout
        if layout is None:
            return "page unknown"
        return f"page {layout.reader_page_number}, pdf page {layout.page_number}"
