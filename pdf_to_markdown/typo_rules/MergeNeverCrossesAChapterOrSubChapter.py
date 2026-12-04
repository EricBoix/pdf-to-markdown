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
