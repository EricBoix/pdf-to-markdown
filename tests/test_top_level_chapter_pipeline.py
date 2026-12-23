"""End-to-end pipeline on a document made of top level chapters.

The 5-page fixture PDF (see generate_pdf.make_top_level_chapter_fixture_pdf) is run
through a Document: each top level chapter is broken into numbered
sub-chapters, each sub-chapter into paragraphs and sentences.
"""

import pytest

from pdf_to_markdown import (
    Document,
    MesoChapter,
    TopLevelChapter,
)

from .fixtures.fixture_structural_info import build_top_level_chapter_fixture_document
from .fixtures.generate_pdf import make_top_level_chapter_fixture_pdf


@pytest.fixture
def top_level_chapter_document(tmp_path):
    pdf_path = tmp_path / "top_level_chapter_fixture.pdf"
    make_top_level_chapter_fixture_pdf(str(pdf_path))
    return build_top_level_chapter_fixture_document(str(pdf_path))


def _sentences_of(sub_chapter):
    return [
        sentence
        for paragraph in sub_chapter.get_sublevels()
        for sentence in paragraph.get_sentences()
    ]


def test_document_holds_two_top_level_chapters(top_level_chapter_document):
    assert isinstance(top_level_chapter_document, Document)
    top_level_chapters = top_level_chapter_document.get_chapters()
    assert all(isinstance(chapter, TopLevelChapter) for chapter in top_level_chapters)
    assert [chapter.name for chapter in top_level_chapters] == ["Part One", "Part Two"]


def test_top_level_chapters_are_broken_into_numbered_sub_chapters(
    top_level_chapter_document,
):
    first_part, second_part = top_level_chapter_document.get_chapters()
    assert all(
        isinstance(sub_chapter, MesoChapter)
        for sub_chapter in first_part.get_sublevels() + second_part.get_sublevels()
    )
    assert [sub_chapter.name for sub_chapter in first_part.get_sublevels()] == [
        "Alpha",
        "Beta",
    ]
    assert [
        sub_chapter.reference.text for sub_chapter in first_part.get_sublevels()
    ] == ["1.1", "1.2"]
    assert [sub_chapter.name for sub_chapter in second_part.get_sublevels()] == [
        "Gamma"
    ]
    assert [
        sub_chapter.reference.text for sub_chapter in second_part.get_sublevels()
    ] == ["2.1"]


def test_sub_chapters_are_broken_into_sentences(top_level_chapter_document):
    first_part, second_part = top_level_chapter_document.get_chapters()
    alpha, beta = first_part.get_sublevels()
    gamma = second_part.get_sublevels()[0]
    assert [sentence.text for sentence in _sentences_of(alpha)] == [
        "First alpha sentence.",
        "Second alpha sentence.",
    ]
    assert [sentence.text for sentence in _sentences_of(beta)] == ["Beta sentence."]
    assert [sentence.text for sentence in _sentences_of(gamma)] == ["Gamma sentence."]


def test_each_page_knows_its_top_level_chapter(top_level_chapter_document):
    first_part, second_part = top_level_chapter_document.get_chapters()
    assert [
        (page.page_number, page.chapter_name, page.chapter_page_number)
        for page in first_part.pages
    ] == [(0, "Part One", 0), (1, "Part One", 0), (2, "Part One", 0)]
    assert [
        (page.page_number, page.chapter_name, page.chapter_page_number)
        for page in second_part.pages
    ] == [(3, "Part Two", 3), (4, "Part Two", 3)]


def test_sentences_keep_the_pdf_page_index_they_come_from(top_level_chapter_document):
    first_part, second_part = top_level_chapter_document.get_chapters()
    alpha, beta = first_part.get_sublevels()
    gamma = second_part.get_sublevels()[0]
    assert [sentence.page_layout.page_number for sentence in _sentences_of(alpha)] == [
        1,
        1,
    ]
    assert [sentence.page_layout.page_number for sentence in _sentences_of(beta)] == [2]
    assert [sentence.page_layout.page_number for sentence in _sentences_of(gamma)] == [
        4
    ]
