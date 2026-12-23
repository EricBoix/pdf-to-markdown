"""The debugging utilities of Traces: what they print of a built document."""

from pdf_to_markdown import (
    Document,
    Numbering,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
)
from pdf_to_markdown.Traces import PrintDocument


def _document():
    layout = PageLayout("iv", 3)
    chapter = TopLevelChapter("Chapter One")
    chapter.page_layout = layout
    paragraph = Paragraph(layout)
    for text in ("It is calm.", "The mind is clear."):
        paragraph.add_sublevel(Sentence(text, layout))
    chapter.add_sublevel(paragraph)
    document = Document("The Book")
    document.add_chapter(chapter)
    Numbering.apply(document)
    return document


def test_the_paragraphs_are_printed_with_their_text(capsys):
    PrintDocument(_document()).paragraphs()
    printed = capsys.readouterr().out
    assert "It is calm. The mind is clear." in printed
    assert "Chapter name:  Chapter One" in printed


def test_the_sentences_are_printed_with_their_reference(capsys):
    PrintDocument(_document()).sentences()
    printed = capsys.readouterr().out
    assert "It is calm." in printed
    assert (
        "Source document: The Book, Chapter 'Chapter One', sentence [1:1.1] "
        "(page iv, pdf page 3)"
    ) in printed
    assert "[1:1.2]" in printed
    # The paragraph says the same, for a paragraph
    assert (
        "### Source document: The Book, Chapter 'Chapter One', paragraph [1:1] "
        "(page iv, pdf page 3)"
    ) in printed
