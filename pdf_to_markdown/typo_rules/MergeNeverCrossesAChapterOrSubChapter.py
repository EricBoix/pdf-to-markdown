from ..HeadingBlock import HeadingBlock
from ..Model import DocumentHierarchicalLevel, Paragraph
from .TypoRule import TypoRule


class MergeNeverCrossesAChapterOrSubChapter(TypoRule):
    """A paragraph is never merged with a paragraph of another chapter or
    sub-chapter: the first text of a chapter or of a sub-chapter starts a
    paragraph, whatever the page break before it looks like.

    Implicit rule: a design choice of pdf-to-markdown, always true.

    Action sites: ParagraphMerger._page_breaks_to_mend (a page that is followed
    by a page opening a chapter is not a page break to mend) and
    ParagraphMerger._merge_across_page_break (two paragraphs that are not owned
    by the same level are not merged). Trap: the second site reports the merge
    that the typographic rules asked for and that this rule refused.
    """

    configurable = False

    def page_break_crosses_a_chapter(self, next_page_opens_a_chapter: bool) -> bool:
        """Whether the page break before a page is a chapter boundary."""
        return next_page_opens_a_chapter

    def boundary_between(
        self, ending_paragraph: Paragraph, starting_paragraph: Paragraph
    ) -> str | None:
        """Why the two paragraphs cannot be merged (they do not stand in the same
        chapter or sub-chapter), None when nothing prevents it."""
        ending_owner = ending_paragraph.owning_hierarchical_level
        starting_owner = starting_paragraph.owning_hierarchical_level
        owners = (
            f"{DocumentHierarchicalLevel.describe_owner(starting_owner)} and "
            f"{DocumentHierarchicalLevel.describe_owner(ending_owner)}"
        )
        if type(starting_owner) is not type(ending_owner):
            return (
                "their respective parents are of different types: "
                f"which are respectively {owners}."
            )
        if starting_owner != ending_owner:
            # (Two meso chapters of different depths are of the same type.)
            return f"they are not siblings: their parents are respectively {owners}."
        return None

    def boundary_between_holders(
        self, ending_holder: HeadingBlock | None, starting_holder: HeadingBlock | None
    ) -> str | None:
        """As boundary_between, for two blocks of a flow, each told by the heading
        that holds it (None for what the document itself holds)."""
        owners = (
            f"{self._describe(starting_holder)} and {self._describe(ending_holder)}"
        )
        if self._is_top_level(starting_holder) != self._is_top_level(ending_holder):
            return (
                "their respective parents are of different types: "
                f"which are respectively {owners}."
            )
        if starting_holder != ending_holder:
            # (Two meso chapters of different depths are of the same type.)
            return f"they are not siblings: their parents are respectively {owners}."
        return None

    @staticmethod
    def _is_top_level(holder: HeadingBlock | None) -> bool | None:
        """The type of a holder: the document (None), a top level chapter or any
        other chapter."""
        return None if holder is None else holder.depth == 1

    @staticmethod
    def _describe(holder: HeadingBlock | None) -> str:
        return (
            "no level"
            if holder is None
            else f"{holder.label} {holder.name!r} (depth {holder.depth})"
        )
