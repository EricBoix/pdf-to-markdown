"""A page that the converter left out of the text leaves a note, in the place of
the page marker it would have had."""

import logging

from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    Document,
    DocumentBuilder,
    PageComment,
    PagePlacer,
    PageInfo,
    PageLayout,
    PageMarker,
    PageRecord,
    Paragraph,
    Sentence,
    StructuralInfoBase,
    TopLevelChapter,
    ConversionSettings,
    PageGeometryRegistry,
)
from pdf_to_markdown import MarkdownWriter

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
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PAGE_IV
    for leaf in leaves:
        chapter.add_sublevel(leaf)
    chapter.renumber_sublevels()
    document = Document("Test")
    document.add_chapter(chapter)
    document.page_plan = PagePlacer(diagnostics=diagnostics).place(
        document,
        [PageRecord.left_out_page(layout, note) for layout, note in left_out_pages],
    )
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(md_file, page_markers, page_plan=document.page_plan).write_sublevels(
        document.get_chapters(), 2, document
    )
    return md_file.file_data_text.strip("\n").split("\n")


class TestNoteComment:
    def test_the_note_tells_what_was_done_and_the_page(self):
        assert PageMarker(12, 13).to_note_comment(NOTE) == (
            "<!-- Converter note: redundant quote removed, page reader=12 " "pdf=13 -->"
        )

    def test_a_page_comment_with_a_note_is_written_as_the_note(self):
        assert PageComment(PAGE_V, note=NOTE).comment == (
            "<!-- Converter note: redundant quote removed, page reader=v " "pdf=5 -->"
        )

    def test_a_page_comment_without_note_is_a_page_marker(self):
        assert PageComment(PAGE_V).comment == "<!-- page reader=v pdf=5 -->"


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
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_IV
        chapter.add_sublevel(_paragraph(("First.", PAGE_IV)))
        chapter.add_sublevel(_paragraph(("Last.", PageLayout(9, 8))))
        chapter.renumber_sublevels()
        document = Document("Test")
        document.add_chapter(chapter)
        inserter = PagePlacer()
        inserter.place(
            document,
            [
                PageRecord.left_out_page(PageLayout(7, 6), NOTE),
                PageRecord.left_out_page(PAGE_V, NOTE),
            ],
        )
        pages = [
            page_comment.page_layout.page_number
            for page_comment, _ in inserter._page_breaks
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


class _Declaring(StructuralInfoBase):
    pages_info = {2: {"drop_page": True}, 5: {"drop_page": True}}
    total_page_number = 8
    # The builder only checks that the levels are declared
    level_splitters = (object,)


class TestPagesDroppedByTheBook:
    def test_each_page_flagged_with_drop_page_leaves_a_note(self):
        builder = DocumentBuilder(
            "unused.pdf",
            Document("Test"),
            _Declaring(),
            ConversionSettings(page_geometries=PageGeometryRegistry()),
        )
        assert [
            (record.page_layout.page_number, record.note)
            for record in builder._left_out_page_records()
        ] == [(2, PageInfo.DROPPED_PAGE_NOTE), (5, PageInfo.DROPPED_PAGE_NOTE)]

    def test_the_note_tells_the_page_in_the_markdown(self):
        lines = _lines(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [(PAGE_V, PageInfo.DROPPED_PAGE_NOTE)],
        )
        assert "<!-- Converter note: page dropped, page reader=v pdf=5 -->" in lines


class TestPageNotes:
    """What was dropped from a page stands right after the marker of the page."""

    HEADER = "running header dropped: '287 THE BOOK'"

    @staticmethod
    def _lines_with_page_notes(leaves, page_notes, diagnostics=None):
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_IV
        for leaf in leaves:
            chapter.add_sublevel(leaf)
        chapter.renumber_sublevels()
        document = Document("Test")
        document.add_chapter(chapter)
        document.page_plan = PagePlacer(diagnostics=diagnostics).place(
            document,
            [PageRecord.page_note(layout, note) for layout, note in page_notes],
        )
        md_file = MdUtils(file_name="unused")
        MarkdownWriter(md_file, True, page_plan=document.page_plan).write_sublevels(
            document.get_chapters(), 2, document
        )
        return md_file.file_data_text.strip("\n").split("\n")

    def test_the_note_stands_after_the_marker_of_its_page(self):
        lines = self._lines_with_page_notes(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [(PAGE_SIX, self.HEADER)],
        )
        marker = lines.index("<!-- page reader=6 pdf=6 -->")
        note = lines.index(
            f"<!-- Converter note: {self.HEADER}, page reader=6 pdf=6 -->"
        )
        assert marker < note < lines.index("Third.")

    def test_the_notes_of_a_page_keep_their_order(self):
        lines = self._lines_with_page_notes(
            [_paragraph(("First.", PAGE_IV))],
            [(PAGE_IV, self.HEADER), (PAGE_IV, "rotated text dropped: 'Axis'")],
        )
        header = next(i for i, line in enumerate(lines) if "running header" in line)
        rotated = next(i for i, line in enumerate(lines) if "rotated text" in line)
        assert lines.index("<!-- page reader=iv pdf=4 -->") < header < rotated

    def test_a_page_that_no_element_starts_on_leaves_its_note_before_the_next_marker(
        self,
    ):
        lines = self._lines_with_page_notes(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [(PAGE_V, self.HEADER)],
        )
        note = next(i for i, line in enumerate(lines) if "running header" in line)
        assert "reader=v pdf=5" in lines[note]
        assert lines.index("<!-- page reader=iv pdf=4 -->") < note
        assert note < lines.index("<!-- page reader=6 pdf=6 -->")

    def test_the_notes_are_no_page_marker_for_the_order_of_the_pages(self):
        inserter = PagePlacer()
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_IV
        chapter.add_sublevel(_paragraph(("First.", PAGE_IV)))
        chapter.renumber_sublevels()
        document = Document("Test")
        document.add_chapter(chapter)
        inserter.place(
            document,
            [
                PageRecord.page_note(PAGE_IV, self.HEADER),
                PageRecord.page_note(PAGE_IV, self.HEADER),
            ],
        )
        assert inserter.violations == []

    def test_a_note_after_the_last_element_is_reported(self, caplog):
        caplog.set_level(logging.WARNING, logger="pdf_to_markdown")
        self._lines_with_page_notes(
            [_paragraph(("First.", PAGE_IV))], [(PAGE_SIX, self.HEADER)]
        )
        assert "follows the last element" in caplog.text


class TestCommentsInARow:
    """Comments that follow each other between two blocks stand on consecutive
    lines, as they do within a paragraph: an empty line between them is of no
    use."""

    def test_the_note_of_a_page_left_out_and_the_next_marker_are_joined(self):
        lines = _lines(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [(PAGE_V, NOTE)],
        )
        note = next(i for i, line in enumerate(lines) if "Converter note" in line)
        assert lines[note + 1] == "<!-- page reader=6 pdf=6 -->"
        assert lines[note - 1] == ""
        assert lines[note + 2] == ""

    def test_the_marker_and_the_notes_of_its_page_are_joined(self):
        lines = TestPageNotes._lines_with_page_notes(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [
                (PAGE_SIX, TestPageNotes.HEADER),
                (PAGE_SIX, "rotated text dropped: 'Axis'"),
            ],
        )
        marker = lines.index("<!-- page reader=6 pdf=6 -->")
        assert "running header" in lines[marker + 1]
        assert "rotated text" in lines[marker + 2]
        assert lines[marker - 1] == "" and lines[marker + 3] == ""
        assert lines[marker + 4] == "Third."

    def test_the_comments_in_a_row_are_not_indented_outside_a_list(self):
        lines = _lines(
            [_paragraph(("First.", PAGE_IV)), _paragraph(("Third.", PAGE_SIX))],
            [(PAGE_V, NOTE)],
        )
        assert not any(line.startswith(" ") for line in lines)
