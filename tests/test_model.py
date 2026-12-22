"""Tests for the in-memory document-model operations.

These tests exercise the data-structure layer (PageLayout, Sentence, Paragraph,
DocumentHierarchicalLevel hierarchy) without any I/O or text-transformation
logic.
"""

import dataclasses

import pytest
from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    MarkdownWriter,
    Document,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
)


class TestPageLayout:
    def test_int_reader_page_number_stored(self):
        layout = PageLayout(42, 10)
        assert layout.reader_page_number == 42
        assert layout.page_number == 10

    def test_str_reader_page_number_stored(self):
        layout = PageLayout("xii", 5)
        assert layout.reader_page_number == "xii"
        assert layout.page_number == 5

    def test_a_layout_is_immutable(self):
        layout = PageLayout(1, 0)
        with pytest.raises(dataclasses.FrozenInstanceError):
            layout.page_number = 5
        assert layout.page_number == 0

    def test_layouts_of_the_same_page_are_equal_and_hash_alike(self):
        assert PageLayout("iv", 3) == PageLayout("iv", 3)
        assert hash(PageLayout("iv", 3)) == hash(PageLayout("iv", 3))
        assert PageLayout("iv", 3) != PageLayout("iv", 4)
        assert PageLayout("iv", 3) != PageLayout("v", 3)

    def test_the_page_index_of_a_page_with_a_text_reader_number_is_an_int(self):
        assert PageLayout("iv", "3").page_number == 3


class TestSentence:
    def _layout(self):
        return PageLayout(1, 0)

    def test_text_stored(self):
        sentence = Sentence("Hello world.", self._layout())
        assert sentence.text == "Hello world."

    def test_append_joins_with_space(self):
        sentence = Sentence("First part", self._layout())
        other = Sentence("second part.", self._layout())
        sentence.append(other)
        assert sentence.text == "First part second part."


class TestDocumentHierarchicalLevel:
    def _chapter_with_doc(self):
        doc = Document("Test")
        chapter = TopLevelChapter("Chapter")
        doc.add_chapter(chapter)
        return chapter

    def _para(self, page_number=0):
        return Paragraph(PageLayout(page_number + 1, page_number))

    def test_add_sublevel_sets_parent_back_ref(self):
        chapter = self._chapter_with_doc()
        para = self._para()
        chapter.add_sublevel(para)
        assert para.owning_hierarchical_level is chapter

    def test_renumber_sublevels_produces_one_based_indices(self):
        chapter = self._chapter_with_doc()
        for page_number in range(3):
            chapter.add_sublevel(self._para(page_number))
        chapter.renumber_sublevels()
        for index, sublevel in enumerate(chapter.get_sublevels(), start=1):
            assert sublevel.number == index

    def test_remove_sublevel_decreases_count(self):
        chapter = self._chapter_with_doc()
        para = self._para()
        chapter.add_sublevel(para)
        assert len(chapter.get_sublevels()) == 1
        chapter.remove_sublevel(para)
        assert chapter.get_sublevels() is None or len(chapter.get_sublevels()) == 0

    def test_remove_absent_sublevel_raises(self):
        chapter = self._chapter_with_doc()
        para = self._para()
        chapter.add_sublevel(para)
        other = self._para()
        with pytest.raises(ValueError):
            chapter.remove_sublevel(other)

    def test_merge_combines_sentences_and_removes_other(self):
        chapter = self._chapter_with_doc()
        layout_0 = PageLayout(1, 0)
        layout_1 = PageLayout(2, 1)
        para1 = Paragraph(layout_0)
        para2 = Paragraph(layout_1)
        chapter.add_sublevel(para1)
        chapter.add_sublevel(para2)
        para1.add_sublevel(Sentence("First.", layout_0))
        para2.add_sublevel(Sentence("Second.", layout_1))

        para1.merge(para2)

        assert len(para1.get_sentences()) == 2
        assert len(chapter.get_sublevels()) == 1
        assert chapter.get_sublevels()[0] is para1


class TestParagraphToMarkdown:
    def test_sentences_joined_into_paragraph(self, tmp_path):
        layout = PageLayout(1, 0)
        para = Paragraph(layout)
        para.add_sublevel(Sentence("First sentence.", layout))
        para.add_sublevel(Sentence("Second sentence.", layout))

        md = MdUtils(file_name=str(tmp_path / "test"), title="Test")
        MarkdownWriter(md).write_sublevels([para], 2)

        assert "First sentence." in md.file_data_text
        assert "Second sentence." in md.file_data_text
