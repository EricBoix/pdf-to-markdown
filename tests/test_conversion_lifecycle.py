"""A StructuralInfoBase can be used for several conversions, one after the other.

The configuration (pages_info ...) is the same from one conversion to the next,
whereas what a conversion produces along the way (the chapter of each page, the
tables cut out of the pages) belongs to that conversion only.
"""

import pytest

from pdf_to_markdown import ConverterError, Document, TableContent

from .fixtures.fixture_structural_info import (
    FixtureConverter,
    FixtureStructuralInfo,
)
from .fixtures.generate_pdf import make_fixture_pdf


@pytest.fixture
def pdf_path(tmp_path):
    path = tmp_path / "fixture.pdf"
    make_fixture_pdf(str(path))
    return path


def _convert(pdf_path, structural_info) -> Document:
    document = Document("Fixture Document")
    FixtureConverter(str(pdf_path), document, structural_info).get_document()
    return document


def test_same_structural_info_converts_twice_with_the_same_result(pdf_path):
    structural_info = FixtureStructuralInfo()
    first_document = _convert(pdf_path, structural_info)
    second_document = _convert(pdf_path, structural_info)
    assert [chapter.name for chapter in second_document.get_chapters()] == [
        chapter.name for chapter in first_document.get_chapters()
    ]
    assert [
        sentence.text
        for chapter in second_document.get_chapters()
        for paragraph in chapter.get_sublevels()
        for sentence in paragraph.get_sentences()
    ] == [
        sentence.text
        for chapter in first_document.get_chapters()
        for paragraph in chapter.get_sublevels()
        for sentence in paragraph.get_sentences()
    ]


def test_tables_of_a_conversion_are_not_left_for_the_next_one(pdf_path):
    structural_info = FixtureStructuralInfo()
    first_converter = FixtureConverter(
        str(pdf_path), Document("First"), structural_info
    )
    first_converter.get_document()
    first_converter._table_registry.add(
        TableContent("Table of the first conversion", None, False)
    )
    second_converter = FixtureConverter(
        str(pdf_path), Document("Second"), structural_info
    )
    second_converter.get_document()
    assert second_converter._table_registry.get("Table of the first conversion") is None


def test_a_conversion_leaves_nothing_of_itself_on_the_structural_info(pdf_path):
    structural_info = FixtureStructuralInfo()
    attributes_before = set(vars(structural_info))
    _convert(pdf_path, structural_info)
    # Whatever is built lazily from the configuration (caches) is created by
    # the constructor, a conversion only fills it.
    assert set(vars(structural_info)) == attributes_before


class TestTheDocumentIsBuiltWhenItIsAskedFor:
    def test_the_construction_of_a_converter_builds_nothing(self, pdf_path):
        document = Document("Fixture Document")
        FixtureConverter(str(pdf_path), document, FixtureStructuralInfo())
        assert not document.get_chapters()

    def test_the_document_is_built_once(self, pdf_path):
        document = Document("Fixture Document")
        converter = FixtureConverter(str(pdf_path), document, FixtureStructuralInfo())
        assert converter.get_document() is document
        chapters = document.get_chapters()
        assert converter.get_document() is document
        assert document.get_chapters() is chapters

    def test_an_error_of_the_conversion_surfaces_when_the_document_is_asked_for(
        self, pdf_path
    ):
        class _WrongPageCount(FixtureStructuralInfo):
            total_page_number = 3

        converter = FixtureConverter(
            str(pdf_path), Document("Fixture Document"), _WrongPageCount()
        )
        with pytest.raises(ConverterError, match="Erroneous number of pages"):
            converter.get_document()

    def test_a_document_whose_build_failed_is_not_built_again(self, pdf_path):
        class _WrongPageCount(FixtureStructuralInfo):
            total_page_number = 3

        converter = FixtureConverter(
            str(pdf_path), Document("Fixture Document"), _WrongPageCount()
        )
        with pytest.raises(ConverterError):
            converter.get_document()
        with pytest.raises(ConverterError, match="failed earlier"):
            converter.get_document()

    def test_the_page_breaks_seen_are_those_of_the_built_document(self, pdf_path):
        converter = FixtureConverter(
            str(pdf_path), Document("Fixture Document"), FixtureStructuralInfo()
        )
        assert converter.page_breaks_seen() is not None
        assert converter._build_finished
