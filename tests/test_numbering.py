"""The numbering pass gives each element of a final document its positional
reference, per kind, at every depth."""

from pdf_to_markdown import (
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    Document,
    MesoChapter,
    Numbering,
    PageLayout,
    Paragraph,
    PositionalReference,
    ReferenceKind,
    Sentence,
    Table,
    TopLevelChapter,
)

PAGE_ONE = PageLayout(1, 0)


def _paragraph(*texts, paragraph_class=Paragraph):
    paragraph = paragraph_class(PAGE_ONE)
    for text in texts:
        paragraph.add_sublevel(Sentence(text, PAGE_ONE))
    return paragraph


def _table():
    return Table(PAGE_ONE, "A table", None, False, [["a", "b"]])


def _texts(elements):
    return [element.reference.text for element in elements]


class TestNumbering:
    def test_nothing_is_numbered_before_the_pass(self):
        chapter = TopLevelChapter("Chapter")
        chapter.add_sublevel(_paragraph("One.", "Two."))
        assert chapter.get_sublevels()[0].reference is None

    def test_every_depth_is_numbered_from_one_per_kind(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        sub_chapter = MesoChapter("Sub chapter", depth=2, label="Section")
        sub_chapter.add_sublevel(_paragraph("A.", "B.", "C."))
        chapter.add_sublevel(_paragraph("One.", "Two."))
        chapter.add_sublevel(sub_chapter)
        document.add_chapter(chapter)
        Numbering.apply(document)
        assert document.reference == PositionalReference()
        assert _texts(document.get_chapters()) == ["1"]
        # The sub-chapter is the first of its kind: the paragraph before it does
        # not take its number
        assert _texts(chapter.get_sublevels()) == ["1:1", "1.1"]
        first_paragraph = chapter.get_sublevels()[0]
        assert _texts(first_paragraph.get_sentences()) == ["1:1.1", "1:1.2"]
        nested_paragraph = sub_chapter.get_sublevels()[0]
        assert _texts(nested_paragraph.get_sentences()) == [
            "1.1:1.1",
            "1.1:1.2",
            "1.1:1.3",
        ]

    def test_the_sub_chapters_are_numbered_among_themselves(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        for number in range(1, 4):
            chapter.add_sublevel(_paragraph(f"Intro {number}."))
        for name in ("A", "B"):
            chapter.add_sublevel(MesoChapter(name, depth=2, label="Section"))
        document.add_chapter(chapter)
        Numbering.apply(document)
        assert _texts(chapter.get_sublevels()) == [
            "1:1",
            "1:2",
            "1:3",
            "1.1",
            "1.2",
        ]

    def test_the_paragraphs_and_the_tables_share_one_counter(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        for element in (_paragraph("One."), _table(), _paragraph("Two.")):
            chapter.add_sublevel(element)
        document.add_chapter(chapter)
        Numbering.apply(document)
        assert _texts(chapter.get_sublevels()) == ["1:1", "1:2", "1:3"]
        assert chapter.get_sublevels()[1].reference.kind is ReferenceKind.PARAGRAPH

    def test_blockquotes_boxes_and_captions_are_paragraphs(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        for paragraph_class in (
            Paragraph,
            BlockQuoteParagraph,
            BoxParagraph,
            CaptionParagraph,
        ):
            chapter.add_sublevel(_paragraph("Text.", paragraph_class=paragraph_class))
        document.add_chapter(chapter)
        Numbering.apply(document)
        assert _texts(chapter.get_sublevels()) == ["1:1", "1:2", "1:3", "1:4"]

    def test_the_references_hold_each_other(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        sub_chapter = MesoChapter("Sub", depth=2, label="Section")
        paragraph = _paragraph("A.")
        sub_chapter.add_sublevel(paragraph)
        chapter.add_sublevel(sub_chapter)
        document.add_chapter(chapter)
        Numbering.apply(document)
        sentence = paragraph.get_sentences()[0]
        assert sentence.reference.parent() == paragraph.reference
        assert paragraph.reference.parent() == sub_chapter.reference
        assert sub_chapter.reference.parent() == chapter.reference
        assert chapter.reference.parent() == document.reference

    def test_the_pass_can_be_run_again_with_the_same_result(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        chapter.add_sublevel(_paragraph("One.", "Two."))
        document.add_chapter(chapter)
        Numbering.apply(document)
        first = _texts(chapter.get_sublevels()[0].get_sentences())
        Numbering.apply(document)
        assert _texts(chapter.get_sublevels()[0].get_sentences()) == first

    def test_a_chapter_numbered_on_its_own_counts_from_the_root(self):
        chapter = TopLevelChapter("Chapter")
        chapter.add_sublevel(_paragraph("One."))
        chapter.add_sublevel(_paragraph("Two."))
        Numbering.apply(chapter)
        assert _texts(chapter.get_sublevels()) == [":1", ":2"]
