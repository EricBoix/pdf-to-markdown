"""A paragraph is never merged with a paragraph of another chapter or sub-chapter."""

from pdf_to_markdown import (
    PageLayout,
    Paragraph,
    ParagraphMerger,
    Sentence,
    StructuralInfoBase,
    MesoChapter,
    TopLevelChapter,
)
from pdf_to_markdown.typo_rules import MergeNeverCrossesAChapterOrSubChapter

from .fixtures.fixture_structural_info import DeclaresTheMergeRules


class _StructuralInfo(DeclaresTheMergeRules, StructuralInfoBase):
    pages_info = {}
    total_page_number = 2


def _paragraph(owner, page_number, text):
    paragraph = Paragraph(PageLayout(page_number + 1, page_number))
    paragraph.add_sublevel(Sentence(text, PageLayout(page_number + 1, page_number)))
    paragraph.renumber_sublevels()
    owner.add_sublevel(paragraph)
    return paragraph


class TestBoundaryBetween:
    def test_nothing_prevents_two_paragraphs_of_the_same_level(self):
        chapter = TopLevelChapter("Chapter")
        rule = MergeNeverCrossesAChapterOrSubChapter()
        assert (
            rule.boundary_between(
                _paragraph(chapter, 0, "It is"), _paragraph(chapter, 1, "calm.")
            )
            is None
        )

    def test_two_sub_chapters_are_a_boundary(self):
        chapter = TopLevelChapter("Chapter")
        first = MesoChapter("First")
        second = MesoChapter("Second")
        rule = MergeNeverCrossesAChapterOrSubChapter()
        reason = rule.boundary_between(
            _paragraph(first, 0, "It is"), _paragraph(second, 1, "calm.")
        )
        assert reason == (
            "they are not siblings: their parents are respectively "
            "SubChapter 'Second' (depth 2) and SubChapter 'First' (depth 2)."
        )
        assert chapter is not None

    def test_a_chapter_and_a_sub_chapter_are_a_boundary(self):
        chapter = TopLevelChapter("Chapter")
        sub_chapter = MesoChapter("Sub")
        rule = MergeNeverCrossesAChapterOrSubChapter()
        reason = rule.boundary_between(
            _paragraph(chapter, 0, "It is"), _paragraph(sub_chapter, 1, "calm.")
        )
        assert "different types" in reason
        assert "SubChapter 'Sub' (depth 2) and Chapter 'Chapter' (depth 1)" in reason

    def test_two_meso_chapters_of_different_depths_are_a_boundary_that_tells_them(
        self,
    ):
        """Two meso chapters are of the same type whatever their depth: the reason
        is what tells them apart."""
        sub_chapter = MesoChapter("Sub", depth=2, label="SubChapter")
        section = MesoChapter("Section", depth=3, label="Section")
        rule = MergeNeverCrossesAChapterOrSubChapter()
        reason = rule.boundary_between(
            _paragraph(sub_chapter, 0, "It is"), _paragraph(section, 1, "calm.")
        )
        assert "they are not siblings" in reason
        assert "Section 'Section' (depth 3) and SubChapter 'Sub' (depth 2)" in reason

    def test_a_page_followed_by_a_chapter_is_a_boundary(self):
        rule = MergeNeverCrossesAChapterOrSubChapter()
        assert rule.page_break_crosses_a_chapter(True)
        assert not rule.page_break_crosses_a_chapter(False)


class TestMergerUsesTheRule:
    def test_the_refused_merge_is_reported_with_the_rule(self, caplog):
        first = MesoChapter("First")
        second = MesoChapter("Second")
        ending = _paragraph(first, 0, "It is")
        starting = _paragraph(second, 1, "calm.")
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            ParagraphMerger(_StructuralInfo())._merge_across_page_break(
                ending, starting, 0, 1
            )
        assert "MergeNeverCrossesAChapterOrSubChapter forbids" in caplog.text
        assert "not siblings" in caplog.text
        assert [sentence.text for sentence in ending.get_sentences()] == ["It is"]


class TestMergeOfLevelsOfDifferentOwners:
    """DocumentHierarchicalLevel.merge refuses to merge what the same level does
    not own, and says which levels own them."""

    def test_the_owners_of_different_types_are_told(self, caplog):
        chapter = TopLevelChapter("Chapter")
        sub_chapter = MesoChapter("Sub")
        first = _paragraph(chapter, 0, "It is")
        second = _paragraph(sub_chapter, 1, "calm.")
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            first.merge(second)
        assert "different types" in caplog.text
        assert "Chapter 'Chapter' (depth 1) and SubChapter 'Sub' (depth 2)" in (
            caplog.text.replace("\n", " ")
        )

    def test_the_owners_of_the_same_type_are_told_with_their_depths(self, caplog):
        sub_chapter = MesoChapter("Sub", depth=2, label="SubChapter")
        section = MesoChapter("Section", depth=3, label="Section")
        first = _paragraph(sub_chapter, 0, "It is")
        second = _paragraph(section, 1, "calm.")
        with caplog.at_level("WARNING", logger="pdf_to_markdown"):
            first.merge(second)
        assert "not siblings" in caplog.text
        assert "SubChapter 'Sub' (depth 2) and Section 'Section' (depth 3)" in (
            caplog.text
        )
        assert [sentence.text for sentence in first.get_sentences()] == ["It is"]


def test_the_rule_is_implicit_a_document_never_declares_it():
    assert MergeNeverCrossesAChapterOrSubChapter.configurable is False
