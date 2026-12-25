"""A blockquote dropped because it repeats a paragraph leaves a note in the
markdown, where it stood."""

from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    OutputProfile,
    BlockQuoteParagraph,
    BlockquoteDeduplicator,
    Document,
    PagePlacer,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
    TreeBuilder,
)

from .fixtures.flow_reader import FlowReader
from pdf_to_markdown import MarkdownWriter
from pdf_to_markdown.typo_rules import BlockquoteRepeatingParagraphIsDropped

NOTE_PREFIX = "<!-- Converter note: redundant quote removed"


def _paragraph(paragraph_class, page_number, *sentence_texts):
    layout = PageLayout(page_number + 1, page_number)
    paragraph = paragraph_class(layout)
    for text in sentence_texts:
        paragraph.add_sublevel(Sentence(text, layout))
    return paragraph


def _markdown_lines(*paragraphs, page_markers=True):
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PageLayout(1, 0)
    for paragraph in paragraphs:
        chapter.add_sublevel(paragraph)
    document = Document("Test")
    document.add_chapter(chapter)
    deduplicator = BlockquoteDeduplicator(BlockquoteRepeatingParagraphIsDropped())
    records = TreeBuilder.fill(document, deduplicator.drop(FlowReader.read(document)))
    document.page_plan = PagePlacer().place(document, records)
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(
        md_file,
        page_plan=document.page_plan,
    ).write_sublevels(document.get_chapters(), 2, document)
    return (
        (
            (OutputProfile.ANNOTATED if page_markers else OutputProfile.CLEAN).strip(
                md_file.file_data_text
            )
        )
        .strip("\n")
        .split("\n")
    )


def _note_lines(lines):
    return [line for line in lines if line.startswith(NOTE_PREFIX)]


class TestNote:
    def test_the_note_stands_where_the_quote_stood_with_its_page(self):
        lines = _markdown_lines(
            _paragraph(Paragraph, 0, "Before."),
            _paragraph(Paragraph, 0, "A quote."),
            _paragraph(BlockQuoteParagraph, 0, "A quote."),
            _paragraph(Paragraph, 0, "After."),
        )
        assert _note_lines(lines) == [f"{NOTE_PREFIX}, page reader=1 pdf=1 -->"]
        note_index = lines.index(_note_lines(lines)[0])
        assert "After." in lines[note_index + 2]
        assert "A quote." in lines[note_index - 2]

    def test_a_quote_ending_its_level_leaves_its_note_after_the_last_element(self):
        lines = _markdown_lines(
            _paragraph(Paragraph, 0, "A quote."),
            _paragraph(BlockQuoteParagraph, 0, "A quote."),
        )
        assert lines[-1].startswith(NOTE_PREFIX)

    def test_two_quotes_dropped_in_a_row_leave_two_notes(self):
        lines = _markdown_lines(
            _paragraph(Paragraph, 0, "First quote.", "Second quote."),
            _paragraph(BlockQuoteParagraph, 0, "First quote."),
            _paragraph(BlockQuoteParagraph, 0, "Second quote."),
            _paragraph(Paragraph, 0, "After."),
        )
        assert len(_note_lines(lines)) == 2

    def test_a_quote_on_the_page_before_the_next_element_is_noted_before_its_marker(
        self,
    ):
        lines = _markdown_lines(
            _paragraph(Paragraph, 0, "A quote."),
            _paragraph(BlockQuoteParagraph, 0, "A quote."),
            _paragraph(Paragraph, 1, "On the next page."),
        )
        note_index = next(
            index for index, line in enumerate(lines) if line.startswith(NOTE_PREFIX)
        )
        marker_index = next(
            index for index, line in enumerate(lines) if "page reader=2" in line
        )
        assert note_index < marker_index

    def test_nothing_is_written_when_the_page_markers_are_not_asked_for(self):
        lines = _markdown_lines(
            _paragraph(Paragraph, 0, "A quote."),
            _paragraph(BlockQuoteParagraph, 0, "A quote."),
            page_markers=False,
        )
        assert not any("<!--" in line for line in lines)

    def test_a_blockquote_that_is_kept_leaves_no_note(self):
        lines = _markdown_lines(
            _paragraph(Paragraph, 0, "The objects arise."),
            _paragraph(BlockQuoteParagraph, 0, "Objects arise."),
        )
        assert _note_lines(lines) == []
