"""The references that an annotated markdown carries are the valid ones:
MarkdownToDocument reads every level, numbers the document with the one numbering
and asserts that the numbering gives the references that the file wrote."""

import pytest

from pdf_to_markdown import (
    Document,
    MarkdownToDocument,
    OutputProfile,
    Paragraph,
    ReferenceDisagreement,
    Table,
    TokenizerData,
)

ANNOTATED = """\
# Book

## Chapter <!-- ref 1 -->

### Sub-chapter <!-- ref 1.1 -->

First sentence. <!-- ref 1.1:1.1 --> Second one. <!-- ref 1.1:1.2 -->

<!-- ref 1.1:2 -->
TABLE 1. A TABLE

| a | b |
| --- | --- |
| 1 | 2 |

1. <!-- ref 1.1:3.1 --> If those whose lord,  
   Ruler of worlds? <!-- ref 1.1:3.2 -->
2. <!-- ref 1.1:4.1 --> Those who are born,  
   And not living. <!-- ref 1.1:4.2 -->

<!-- page reader=3 pdf=4 -->
<!-- Converter note: running header dropped: 'BOOK 3', page reader=3 pdf=4 -->
- A bullet <!-- ref 1.1:5.1 -->
- Another bullet <!-- ref 1.1:6.1 -->

> A quote. <!-- ref 1.1:7.1 --> More. <!-- ref 1.1:7.2 -->

### Second sub-chapter <!-- ref 1.2 -->

Last. <!-- Converter note: footnote 1 dropped --> <!-- ref 1.2:1.1 -->
"""


def _read(tmp_path, markdown) -> Document:
    source = tmp_path / "source.md"
    source.write_text(markdown)
    return MarkdownToDocument(str(source)).get_document()


def _references(document) -> list[str]:
    texts = []

    def walk(level):
        for sublevel in level.get_sublevels() or []:
            texts.append(sublevel.reference.text)
            if isinstance(sublevel, Paragraph):
                texts.extend(s.reference.text for s in sublevel.get_sentences())
            elif not isinstance(sublevel, Table):
                walk(sublevel)

    walk(document)
    return texts


def test_the_references_of_a_file_that_the_converter_wrote_are_the_numbering_of_it(
    tmp_path,
):
    document = _read(tmp_path, ANNOTATED)
    assert _references(document) == [
        "1", "1.1",
        "1.1:1", "1.1:1.1", "1.1:1.2",
        "1.1:2",
        "1.1:3", "1.1:3.1", "1.1:3.2",
        "1.1:4", "1.1:4.1", "1.1:4.2",
        "1.1:5", "1.1:5.1",
        "1.1:6", "1.1:6.1",
        "1.1:7", "1.1:7.1", "1.1:7.2",
        "1.2",
        "1.2:1", "1.2:1.1",
    ]  # fmt: skip


def test_a_reference_that_the_numbering_does_not_give_is_a_disagreement(tmp_path):
    wrong = ANNOTATED.replace("<!-- ref 1.1:1.2 -->", "<!-- ref 1.1:1.3 -->")
    with pytest.raises(ReferenceDisagreement) as raised:
        _read(tmp_path, wrong)
    assert [(w, n) for w, n, _ in raised.value.differences] == [("1.1:1.3", "1.1:1.2")]
    assert "written 1.1:1.3, numbered 1.1:1.2" in str(raised.value)


def test_a_markdown_without_references_is_not_checked(tmp_path):
    document = _read(tmp_path, "# T\n\n## C\n\nOne. Two.\n")
    assert _references(document) == ["1", "1:1", "1:1.1", "1:1.2"]


def test_the_comments_say_where_a_sentence_ends_not_the_tokenizer(tmp_path):
    # The tokenizer would cut after "Dr." and after "e.g."
    markdown = "# T\n\n## C\n\nSee Dr. Smith, e.g. this. <!-- ref 1:1.1 --> Then that. <!-- ref 1:1.2 -->\n"
    document = _read(tmp_path, markdown)
    ((paragraph,),) = [chapter.get_sublevels() for chapter in document.get_chapters()]
    assert [s.text for s in paragraph.get_sentences()] == [
        "See Dr. Smith, e.g. this.",
        "Then that.",
    ]


def test_the_items_of_a_list_after_a_page_break_are_still_a_list(tmp_path):
    # The converter writes the page marker and the note of a page break between
    # two items of a list, with no blank line before the next item
    markdown = (
        "# T\n\n## C\n\n"
        "1. be forced to conclude. <!-- ref 1:1.1 -->\n\n"
        "<!-- page reader=3 pdf=4 -->\n"
        "   <!-- Converter note: running header dropped: 'X' -->\n"
        "2. be forced into a corner; or: <!-- ref 1:2.1 -->\n"
        "3. be forced to wake up. <!-- ref 1:3.1 -->\n"
    )
    document = _read(tmp_path, markdown)
    assert _references(document) == [
        "1", "1:1", "1:1.1", "1:2", "1:2.1", "1:3", "1:3.1",
    ]  # fmt: skip


def test_consecutive_lines_of_one_paragraph_stay_one_paragraph(tmp_path):
    markdown = (
        "# T\n\n## C\n\n"
        "<!-- Converter note: running header dropped: 'X' -->\n"
        "9) Able to do this. <!-- ref 1:1.1 -->\n"
        "10) Back to the start. <!-- ref 1:1.2 -->\n"
    )
    document = _read(tmp_path, markdown)
    assert _references(document) == ["1", "1:1", "1:1.1", "1:1.2"]


def test_a_line_that_starts_with_a_letter_and_a_period_is_text(tmp_path):
    markdown = "# T\n\n## C\n\nOne. <!-- ref 1:1.1 -->\nl. As barriers arise. <!-- ref 1:1.2 -->\n"
    assert _references(_read(tmp_path, markdown)) == ["1", "1:1", "1:1.1", "1:1.2"]


def test_the_caption_between_the_comment_of_a_table_and_the_table_is_its_caption(
    tmp_path,
):
    document = _read(tmp_path, ANNOTATED)
    tables = [
        sublevel
        for chapter in document.get_chapters()
        for sub_chapter in chapter.get_sublevels()
        for sublevel in sub_chapter.get_sublevels()
        if isinstance(sublevel, Table)
    ]
    (table,) = tables
    assert table.caption == "TABLE 1. A TABLE"
    assert table.rows == [["a", "b"], ["1", "2"]]


def test_what_the_converter_writes_from_the_document_read_is_read_back_the_same(
    tmp_path,
):
    document = _read(tmp_path, ANNOTATED)
    written = tmp_path / "written.md"
    document.to_markdown(str(written), OutputProfile.ANNOTATED)
    assert _references(MarkdownToDocument(str(written)).get_document()) == _references(
        document
    )


def test_a_fully_annotated_markdown_is_read_without_the_tokenizer_data(
    tmp_path, monkeypatch
):
    def no_data(language):
        raise AssertionError("the tokenizer data is not needed")

    monkeypatch.setattr(TokenizerData, "require", no_data)
    _read(tmp_path, ANNOTATED)


def test_a_paragraph_without_reference_comments_needs_the_tokenizer_data(
    tmp_path, monkeypatch
):
    required = []
    monkeypatch.setattr(TokenizerData, "require", required.append)
    _read(tmp_path, "# Book\n\n## Chapter\n\nOne sentence. Another one.\n")
    assert required == ["english"]
