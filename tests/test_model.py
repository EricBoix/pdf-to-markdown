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


def test_the_model_imports_values_only():
    """The model is data: what it imports is plain values (the placements of the
    lists, the layout of a page, the plan of the page comments, the writing
    settings, the positional reference), never the machinery that builds or
    writes a document."""
    import ast
    from pathlib import Path

    source = Path(__file__).parent.parent / "pdf_to_markdown" / "Model.py"
    imported = {
        node.module
        for node in ast.walk(ast.parse(source.read_text()))
        if isinstance(node, ast.ImportFrom) and node.level == 1
    }
    assert imported == {
        "NumberedListPlacement",
        "ImplicitListPlacement",
        "PageLayout",
        "PagePlan",
        "PositionalReference",
        "WritingSettings",
    }
