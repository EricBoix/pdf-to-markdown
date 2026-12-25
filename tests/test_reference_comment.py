"""The annotated markdown tells the positional reference of each sentence, of each
sub-chapter and of each table, in a comment; the other profiles do not."""

import pytest
from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    Document,
    MarkdownWriter,
    MesoChapter,
    OutputProfile,
    Numbering,
    PageLayout,
    Paragraph,
    PositionalReference,
    ReferenceComment,
    Sentence,
    Table,
    TopLevelChapter,
)

PAGE_ONE = PageLayout(1, 0)


def _paragraph(*texts):
    paragraph = Paragraph(PAGE_ONE)
    for text in texts:
        paragraph.add_sublevel(Sentence(text, PAGE_ONE))
    return paragraph


def _document():
    document = Document("Test")
    chapter = TopLevelChapter("Chapter")
    chapter.add_sublevel(_paragraph("One.", "Two."))
    sub_chapter = MesoChapter("Stop.", depth=2, label="Section")
    sub_chapter.add_sublevel(_paragraph("Three."))
    sub_chapter.add_sublevel(Table(PAGE_ONE, "A table", None, False, [["a", "b"]]))
    chapter.add_sublevel(sub_chapter)
    document.add_chapter(chapter)
    Numbering.apply(document)
    return document


def _annotated(maximum_line_length=None) -> str:
    document = _document()
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(md_file, maximum_line_length).write_sublevels(
        document.get_chapters(), 2, document
    )
    return md_file.file_data_text


class TestReferenceComment:
    def test_the_comment_tells_the_text_of_the_reference(self):
        reference = PositionalReference((3, 2), 5, 1)
        assert ReferenceComment.of(reference) == "<!-- ref 3.2:5.1 -->"
        assert ReferenceComment.parse("<!-- ref 3.2:5.1 -->") == reference

    @pytest.mark.parametrize(
        "text", ["<!-- page reader=1 pdf=1 -->", "<!-- ref 03 -->", "<!-- ref -->"]
    )
    def test_anything_else_is_not_a_reference_comment(self, text):
        assert ReferenceComment.parse(text) is None


class TestWritten:
    def test_a_sentence_is_followed_by_its_comment(self):
        assert "One. <!-- ref 1:1.1 --> Two. <!-- ref 1:1.2 -->" in _annotated()

    def test_a_sub_chapter_has_its_comment_after_its_header(self):
        # (after the markdownlint guard of a header that ends with a point)
        assert (
            "### Stop.<!-- markdownlint-disable-line MD026 --> <!-- ref 1.1 -->"
            in _annotated()
        )

    def test_a_table_has_its_comment_on_a_line_of_its_own(self):
        lines = _annotated().split("\n")
        index = lines.index("<!-- ref 1.1:2 -->")
        assert lines[index - 1] == "" and lines[index + 1] == ""
        assert lines[index + 2].startswith("|")

    def test_a_comment_is_not_broken_by_the_wrapping(self):
        for line in _annotated(maximum_line_length=10).split("\n"):
            assert line.count("<!--") == line.count("-->")

    def test_the_other_profiles_do_not_hold_it(self):
        for profile in (OutputProfile.CLEAN, OutputProfile.MARKERS):
            assert "ref" not in profile.strip(_annotated())
        assert "One. Two." in OutputProfile.CLEAN.strip(_annotated())
        assert "### Stop." in OutputProfile.CLEAN.strip(_annotated()).split("\n")
