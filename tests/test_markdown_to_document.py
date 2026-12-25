"""MarkdownToDocument gives the references that the converter gives for the same
structure: it builds the same model and numbers it with the same pass."""

import pytest

from pdf_to_markdown import (
    BlockQuoteParagraph,
    Document,
    MarkdownToDocument,
    Numbering,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
)


def _read(tmp_path, markdown):
    source = tmp_path / "source.md"
    source.write_text(markdown)
    return MarkdownToDocument(str(source)).get_document()


def _references(document):
    """The reference of every element, as text, in reading order: the chapters, the
    paragraphs, their sentences."""
    texts = []
    for chapter in document.get_chapters():
        texts.append(chapter.reference.text)
        for paragraph in chapter.get_sublevels():
            texts.append(paragraph.reference.text)
            texts.extend(
                sentence.reference.text for sentence in paragraph.get_sentences()
            )
    return texts


MARKDOWN = """# Title

## First chapter

One sentence. Another one.

A second paragraph.

## Second chapter

Alone.
"""


def test_a_document_read_from_markdown_is_numbered_by_the_one_pass(tmp_path):
    document = _read(tmp_path, MARKDOWN)
    assert _references(document) == [
        "1",
        "1:1",
        "1:1.1",
        "1:1.2",
        "1:2",
        "1:2.1",
        "2",
        "2:1",
        "2:1.1",
    ]


def test_the_converter_gives_the_same_references_to_the_same_structure(tmp_path):
    layout = PageLayout(1, 0)
    built = Document("Title")
    for sentences_by_paragraph in (
        (("One sentence.", "Another one."), ("A second paragraph.",)),
        (("Alone.",),),
    ):
        chapter = TopLevelChapter("Chapter")
        for sentences in sentences_by_paragraph:
            paragraph = Paragraph(layout)
            for text in sentences:
                paragraph.add_sublevel(Sentence(text, layout))
            chapter.add_sublevel(paragraph)
        built.add_chapter(chapter)
    Numbering.apply(built)
    assert _references(_read(tmp_path, MARKDOWN)) == _references(built)


def test_a_blockquote_is_a_paragraph_of_the_leaf_counter(tmp_path):
    document = _read(tmp_path, "# T\n\n## C\n\nBefore.\n\n> Quoted.\n\nAfter.\n")
    (chapter,) = document.get_chapters()
    assert [type(leaf) for leaf in chapter.get_sublevels()] == [
        Paragraph,
        BlockQuoteParagraph,
        Paragraph,
    ]
    assert [leaf.reference.text for leaf in chapter.get_sublevels()] == [
        "1:1",
        "1:2",
        "1:3",
    ]


def test_the_definitions_of_the_footnotes_are_the_last_paragraphs_of_the_last_chapter(
    tmp_path,
):
    document = _read(tmp_path, "# T\n\n## C\n\nA claim.[^one]\n\n[^one]: The note.\n")
    (chapter,) = document.get_chapters()
    assert [leaf.reference.text for leaf in chapter.get_sublevels()] == ["1:1", "1:2"]
    assert "[^one]: The note." in chapter.get_sublevels()[-1].get_markdown_text()


def test_the_same_file_read_twice_gives_the_same_references(tmp_path):
    assert _references(_read(tmp_path, MARKDOWN)) == _references(
        _read(tmp_path, MARKDOWN)
    )


class TestTheDeeperHeaders:
    """MarkdownToDocument reads a header of every level: level 1 is the title of
    the document, level 2 a chapter, level 3 a sub-chapter, and so on. It used to
    know two levels only (a limit that these tests recorded), so that it could not
    give the references of a book that has three."""

    def test_a_heading_of_level_3_opens_a_sub_chapter(self, tmp_path):
        document = _read(
            tmp_path, "# T\n\n## C\n\nBefore.\n\n### Deeper\n\nAfter the heading.\n"
        )
        (chapter,) = document.get_chapters()
        before, deeper = chapter.get_sublevels()
        assert before.reference.text == "1:1"
        assert (deeper.name, deeper.reference.text) == ("Deeper", "1.1")
        (after,) = deeper.get_sublevels()
        assert (after.get_markdown_text(), after.reference.text) == (
            "After the heading.",
            "1.1:1",
        )

    def test_a_level_that_the_markdown_skips_is_held_by_the_nearest_shallower(
        self, tmp_path
    ):
        document = _read(tmp_path, "# T\n\n## C\n\n#### Deep\n\nText.\n")
        (chapter,) = document.get_chapters()
        (deep,) = chapter.get_sublevels()
        assert (deep.name, deep.reference.text) == ("Deep", "1.1")
