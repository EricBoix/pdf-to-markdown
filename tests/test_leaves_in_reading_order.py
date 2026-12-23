"""leaves_in_reading_order: the paragraphs and tables under a level."""

import pytest

from pdf_to_markdown import (
    BlockQuoteParagraph,
    ConverterError,
    ExtractedPage,
    PageLayout,
    Paragraph,
    ParagraphMerger,
    Sentence,
    StructuralInfoBase,
    MesoChapter,
    Table,
    TopLevelChapter,
)

from .fixtures.flow_of import merged


def _layout(page_number=1):
    return PageLayout(page_number, page_number)


def _paragraph(paragraph_class=Paragraph, page_number=1):
    paragraph = paragraph_class(_layout(page_number))
    paragraph.add_sublevel(Sentence("A sentence.", _layout(page_number)))
    return paragraph


def _table():
    return Table(_layout(), "a table", None, False, [["cell"]])


def test_leaves_of_a_chapter_come_in_reading_order():
    chapter = TopLevelChapter("Chapter")
    first = _paragraph()
    quote = _paragraph(BlockQuoteParagraph)
    table = _table()
    last = _paragraph()
    for leaf in (first, quote, table, last):
        chapter.add_sublevel(leaf)
    assert list(chapter.leaves_in_reading_order()) == [
        first,
        quote,
        table,
        last,
    ]


def test_leaves_are_found_whatever_their_depth():
    top_level_chapter = TopLevelChapter("Top level chapter")
    direct = _paragraph()
    first_sub_chapter = MesoChapter("First")
    in_first = _paragraph()
    table = _table()
    first_sub_chapter.add_sublevel(in_first)
    first_sub_chapter.add_sublevel(table)
    second_sub_chapter = MesoChapter("Second")
    quote = _paragraph(BlockQuoteParagraph)
    second_sub_chapter.add_sublevel(quote)
    for sublevel in (direct, first_sub_chapter, second_sub_chapter):
        top_level_chapter.add_sublevel(sublevel)
    assert list(top_level_chapter.leaves_in_reading_order()) == [
        direct,
        in_first,
        table,
        quote,
    ]


def test_a_paragraph_is_a_leaf_whose_sentences_are_not_visited():
    chapter = TopLevelChapter("Chapter")
    chapter.add_sublevel(_paragraph())
    assert all(
        not isinstance(leaf, Sentence) for leaf in chapter.leaves_in_reading_order()
    )


def test_level_without_sublevel_has_no_leaf():
    assert list(TopLevelChapter("Empty").leaves_in_reading_order()) == []
    sub_chapter_without_content = MesoChapter("Empty")
    top_level_chapter = TopLevelChapter("Top level chapter")
    top_level_chapter.add_sublevel(sub_chapter_without_content)
    assert list(top_level_chapter.leaves_in_reading_order()) == []


def test_something_else_than_a_level_or_a_leaf_is_reported():
    chapter = TopLevelChapter("Chapter")
    chapter.add_sublevel(Sentence("Not expected here.", _layout()))
    with pytest.raises(ConverterError, match="Sentence found among the sublevels"):
        list(chapter.leaves_in_reading_order())


class _StructuralInfo(StructuralInfoBase):
    total_page_number = 2
    pages_info = {}


def test_chapter_without_content_is_left_alone_by_the_merger(caplog):
    # The walkers of the merger used to fail on a chapter that holds no
    # sublevel at all ('NoneType' object is not iterable).
    chapter = TopLevelChapter("Chapter")
    for page_number in (1, 2):
        chapter.add_page(ExtractedPage(page_number, _layout(page_number), None))
    merger = ParagraphMerger(_StructuralInfo())
    with caplog.at_level("WARNING", logger="pdf_to_markdown"):
        document = merged(merger, "merge_paragraphs", chapter)
        document = merged(merger, "merge_blockquotes", document.get_chapters()[0])
    assert document.get_chapters()[0].get_sublevels() is None
    assert "No paragraph with page number 2 found" in caplog.text
