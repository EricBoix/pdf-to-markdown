"""The numbering pass numbers a final document, at every depth."""

from pdf_to_markdown import (
    Document,
    MesoChapter,
    Numbering,
    PageBreak,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
)

PAGE_ONE = PageLayout(1, 0)
PAGE_TWO = PageLayout(2, 1)


def _paragraph(*texts):
    paragraph = Paragraph(PAGE_ONE)
    for text in texts:
        paragraph.add_sublevel(Sentence(text, PAGE_ONE))
    return paragraph


class TestNumbering:
    def test_nothing_is_numbered_before_the_pass(self):
        chapter = TopLevelChapter("Chapter")
        chapter.add_sublevel(_paragraph("One.", "Two."))
        assert chapter.get_sublevels()[0].number is None

    def test_every_depth_is_numbered_from_one(self):
        document = Document("Test")
        chapter = TopLevelChapter("Chapter")
        sub_chapter = MesoChapter("Sub chapter", depth=2, label="Section")
        sub_chapter.add_sublevel(_paragraph("A.", "B.", "C."))
        chapter.add_sublevel(_paragraph("One.", "Two."))
        chapter.add_sublevel(sub_chapter)
        document.add_chapter(chapter)
        Numbering.apply(document)
        assert [chapter.number for chapter in document.get_chapters()] == [1]
        assert [sublevel.number for sublevel in chapter.get_sublevels()] == [1, 2]
        first_paragraph = chapter.get_sublevels()[0]
        assert [sentence.number for sentence in first_paragraph.get_sentences()] == [
            1,
            2,
        ]
        nested_paragraph = sub_chapter.get_sublevels()[0]
        assert [sentence.number for sentence in nested_paragraph.get_sentences()] == [
            1,
            2,
            3,
        ]

    def test_a_page_break_takes_no_number_and_shifts_none(self):
        paragraph = _paragraph("One.", "Two.")
        paragraph.sublevels.insert(1, PageBreak(PAGE_TWO))
        Numbering.apply(paragraph)
        assert [sentence.number for sentence in paragraph.get_sentences()] == [1, 2]
