"""Sections designated by the dropped_sections of a StructuralInfoBase."""

import pytest

from pdf_to_markdown import (
    ConverterError,
    Document,
    SectionDropper,
    MesoChapter,
    PageLayout,
    TopLevelChapter,
    Numbering,
    TreeBuilder,
)

from .fixtures.flow_reader import FlowReader
from .fixtures.fixture_structural_info import (
    FixtureConverter,
    FixtureStructuralInfo,
)
from .fixtures.generate_pdf import make_fixture_pdf


class _DroppingChapterTwoStructuralInfo(FixtureStructuralInfo):
    dropped_sections = ["chapter TWO"]


class _DroppingUnknownStructuralInfo(FixtureStructuralInfo):
    dropped_sections = ["No such section"]


class _DroppingNestedStructuralInfo(FixtureStructuralInfo):
    dropped_sections = ["Shared title"]


def _drop(document, structural_info):
    """The sections dropped from the document, on the flow; the records of the
    dropped sections."""
    flow = SectionDropper(structural_info).drop(FlowReader.read(document))
    return TreeBuilder.fill(document, flow)


def _build_document(pdf_path, structural_info) -> Document:
    document = Document("Fixture Document")
    FixtureConverter(str(pdf_path), document, structural_info).get_document()
    return document


@pytest.fixture
def pdf_path(tmp_path):
    path = tmp_path / "fixture.pdf"
    make_fixture_pdf(str(path))
    return path


def test_default_drops_nothing(pdf_path):
    document = _build_document(pdf_path, FixtureStructuralInfo())
    assert [chapter.name for chapter in document.get_chapters()] == [
        "Chapter One",
        "Chapter Two",
    ]


def test_dropped_chapter_is_case_insensitive(pdf_path):
    document = _build_document(pdf_path, _DroppingChapterTwoStructuralInfo())
    chapters = document.get_chapters()
    assert [chapter.name for chapter in chapters] == ["Chapter One"]
    assert chapters[0].reference.text == "1"


def test_unmatched_dropped_section_raises(pdf_path):
    with pytest.raises(ConverterError):
        _build_document(pdf_path, _DroppingUnknownStructuralInfo())


def test_every_level_with_the_title_is_dropped_at_any_depth():
    document = Document("Nested")
    kept = TopLevelChapter("Kept")
    for title in ("Shared title", "Other"):
        kept.add_chapter(MesoChapter(title))
    document.add_chapter(kept)
    document.add_chapter(TopLevelChapter("Shared title"))

    _drop(document, _DroppingNestedStructuralInfo())

    assert [chapter.name for chapter in document.get_chapters()] == ["Kept"]
    kept = document.get_chapters()[0]
    assert [chapter.name for chapter in kept.get_chapters()] == ["Other"]
    Numbering.apply(document)
    assert kept.get_chapters()[0].reference.text == "1.1"


def test_a_dropped_section_leaves_a_note_where_it_stood():
    document = Document("Notes")
    first = TopLevelChapter("First")
    dropped = TopLevelChapter("Shared title")
    last = TopLevelChapter("Last")
    for chapter, page_number in ((first, 1), (dropped, 2), (last, 3)):
        chapter.page_layout = PageLayout(page_number, page_number - 1)
        document.add_chapter(chapter)

    (note,) = _drop(document, _DroppingNestedStructuralInfo())

    first, last = document.get_chapters()
    assert note.note == "section dropped: 'Shared title'"
    assert note.page_layout.page_number == 1
    assert note.before is last and note.after is first


def test_a_section_that_was_all_its_level_held_cannot_be_noted(caplog):
    document = Document("Alone")
    alone = TopLevelChapter("Shared title")
    alone.page_layout = PageLayout(1, 0)
    document.add_chapter(alone)

    assert _drop(document, _DroppingNestedStructuralInfo()) == []
    assert "cannot be placed" in caplog.text
