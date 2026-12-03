"""A page that the converter left out of the text leaves a note, in the place of
the page marker it would have had."""

import logging

from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    Document,
    PageBreak,
    PageBreakInserter,
    PageLayout,
    PageMarker,
    Paragraph,
    Sentence,
    TopLevelChapterOfParagraphs,
)
from pdf_to_markdown.Model import DocumentHierarchicalLevel

PAGE_IV = PageLayout("iv", 3)
PAGE_V = PageLayout("v", 4)
PAGE_SIX = PageLayout(6, 5)
NOTE = "redundant quote removed"


def _paragraph(*sentences):
    paragraph = Paragraph(sentences[0][1])
    for text, layout in sentences:
        paragraph.add_sublevel(Sentence(text, layout))
    paragraph.renumber_sublevels()
    return paragraph


def _lines(leaves, left_out_pages, page_markers=True, diagnostics=None):
    chapter = TopLevelChapterOfParagraphs("Chapter")
    chapter.page_layout = PAGE_IV
    for leaf in leaves:
        chapter.add_sublevel(leaf)
    chapter.renumber_sublevels()
    document = Document("Test")
    document.add_chapter(chapter)
    PageBreakInserter(diagnostics=diagnostics).insert_page_breaks(
        document, left_out_pages
    )
    md_file = MdUtils(file_name="unused")
    DocumentHierarchicalLevel.write_sublevels_to_markdown(
        md_file, document.get_chapters_with_page_breaks(), 2, page_markers
    )
    return md_file.file_data_text.strip("\n").split("\n")


class TestNoteComment:
    def test_the_note_tells_what_was_done_and_the_page(self):
        assert PageMarker(12, 13).to_note_comment(NOTE) == (
            "<!-- Converter note: redundant quote removed, page reader=12 " "pdf=13 -->"
        )

    def test_a_page_break_with_a_note_is_written_as_the_note(self):
        assert PageBreak(PAGE_V, note=NOTE).comment == (
            "<!-- Converter note: redundant quote removed, page reader=v " "pdf=5 -->"
        )

    def test_a_page_break_without_note_is_a_page_marker(self):
        assert PageBreak(PAGE_V).comment == "<!-- page reader=v pdf=5 -->"


class TestInserter:
    def test_the_note_stands_where_the_page_would_be_between_two_paragraphs(self):
        lines = _lines(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [(PAGE_V, NOTE)],
        )
        notes = [index for index, line in enumerate(lines) if "Converter note" in line]
        markers = [index for index, line in enumerate(lines) if "<!-- page" in line]
        assert len(notes) == 1 and len(markers) == 2
        assert markers[0] < notes[0] < markers[1]
        assert "reader=v pdf=5" in lines[notes[0]]

    def test_within_a_paragraph_the_note_and_the_marker_enclose_no_empty_line(self):
        lines = _lines(
            [_paragraph(("First sentence", PAGE_IV), ("goes on.", PAGE_SIX))],
            [(PAGE_V, NOTE)],
        )
        note_index = next(
            index for index, line in enumerate(lines) if "Converter note" in line
        )
        assert lines[note_index - 1] == "First sentence"
        assert lines[note_index + 1] == "<!-- page reader=6 pdf=6 -->"
        assert lines[note_index + 2] == "goes on."

    def test_nothing_is_written_when_the_page_markers_are_not_asked_for(self):
        lines = _lines(
            [_paragraph(("First sentence", PAGE_IV), ("goes on.", PAGE_SIX))],
            [(PAGE_V, NOTE)],
            page_markers=False,
        )
        assert not any("<!--" in line for line in lines)

    def test_the_pages_of_the_notes_come_in_the_order_of_the_pages(self):
        chapter = TopLevelChapterOfParagraphs("Chapter")
        chapter.page_layout = PAGE_IV
        chapter.add_sublevel(_paragraph(("First.", PAGE_IV)))
        chapter.add_sublevel(_paragraph(("Last.", PageLayout(9, 8))))
        chapter.renumber_sublevels()
        document = Document("Test")
        document.add_chapter(chapter)
        inserter = PageBreakInserter()
        inserter.insert_page_breaks(
            document, [(PageLayout(7, 6), NOTE), (PAGE_V, NOTE)]
        )
        pages = [
            page_break.page_layout.page_number
            for page_break, _ in inserter._page_breaks
        ]
        assert pages == [3, 4, 6, 8]
        assert inserter.violations == []

    def test_a_page_left_out_after_the_last_element_is_reported(self, caplog):
        caplog.set_level(logging.WARNING, logger="pdf_to_markdown")
        _lines(
            [_paragraph(("First.", PAGE_IV))],
            [(PAGE_SIX, NOTE)],
        )
        assert "follows the last element" in caplog.text
