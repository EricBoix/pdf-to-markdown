from dataclasses import dataclass

from .PageLayout import PageLayout


@dataclass(frozen=True)
class HeadingBlock:
    """A chapter, a sub-chapter, a section...: the heading of a part of the flow
    (see Flow). The blocks that follow it, up to the next block of a depth that is
    not deeper than its own, are the part."""

    id: int
    name: str
    # The depth of the level in the hierarchy of the book (see
    # StructuralInfoBase.level_names): 1 for a top level chapter, 2 or more for
    # the other levels
    depth: int
    # How the book calls this level (e.g. "Chapter", "SubChapter"), for the
    # references
    label: str
    page_layout: PageLayout | None
    # For a top level chapter: the original pages that constitute it (see
    # TopLevelChapter.pages), as ParagraphMerger reads them to find the page
    # breaks to mend. Interim: the page numbers alone are the target.
    pages: tuple = ()
