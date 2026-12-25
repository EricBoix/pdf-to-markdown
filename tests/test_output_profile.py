"""The profiles of the markdown: which comments each one writes, and the rule that
takes the comments of one away from the other."""

import pytest

from pdf_to_markdown import (
    Document,
    ListAnnotationPass,
    OutputProfile,
    PageComment,
    PageLayout,
    Paragraph,
    PagePlan,
    Sentence,
    TopLevelChapter,
    ConversionSettings,
)

PAGE_IV = PageLayout("iv", 3)
PAGE_V = PageLayout("v", 4)
PAGE_SIX = PageLayout(6, 5)

MARKER = "<!-- page reader={reader} pdf={pdf} -->"


def _paragraph(*sentences):
    paragraph = Paragraph(sentences[0][1])
    for text, layout in sentences:
        paragraph.add_sublevel(Sentence(text, layout))
    return paragraph


def _document():
    """A document that holds every kind of comment: markers between the elements
    and inside a paragraph, a note in place of a marker, a footnote mark dropped, a
    header that needs the markdownlint guard."""
    chapter = TopLevelChapter("Done.")
    chapter.page_layout = PAGE_IV
    first = _paragraph(("It is calm.", PAGE_IV), ("The mind is clear.", PAGE_V))
    first.get_sentences()[0].dropped_footnote_marks = ((2, "3"),)
    second = _paragraph(("Another paragraph.", PAGE_V))
    third = _paragraph(("The last one.", PAGE_SIX))
    for paragraph in (first, second, third):
        chapter.add_sublevel(paragraph)
    document = Document("Test")
    document.add_chapter(chapter)
    plan = PagePlan()
    plan.add(chapter, 0, PageComment(PAGE_IV))
    plan.add(first, 1, PageComment(PAGE_V))
    plan.add(chapter, 3, PageComment(PAGE_SIX, note="page dropped"))
    plan.add(chapter, 3, PageComment(PageLayout(7, 6)))
    document.page_plan = plan
    ListAnnotationPass(ConversionSettings()).annotate(document)
    return document


def _markdown(tmp_path, document, profile):
    path = tmp_path / f"{profile.value}.md"
    document.to_markdown(str(path), profile)
    return path.read_text()


class TestWhatEachProfileWrites:
    def test_the_clean_markdown_has_no_comment(self, tmp_path):
        assert "<!--" not in _markdown(tmp_path, _document(), OutputProfile.CLEAN)

    def test_the_markers_markdown_has_the_page_markers_only(self, tmp_path):
        markdown = _markdown(tmp_path, _document(), OutputProfile.MARKERS)
        assert MARKER.format(reader="iv", pdf=4) in markdown
        assert MARKER.format(reader="v", pdf=5) in markdown
        assert MARKER.format(reader=7, pdf=7) in markdown
        # No note, no footnote mark, no guard
        assert "Converter note" not in markdown
        assert "markdownlint" not in markdown
        assert markdown.count("<!--") == 3

    def test_the_annotated_markdown_has_every_comment(self, tmp_path):
        markdown = _markdown(tmp_path, _document(), OutputProfile.ANNOTATED)
        assert MARKER.format(reader="iv", pdf=4) in markdown
        assert "Converter note: page dropped, page reader=6 pdf=6" in markdown
        assert "Converter note: footnote 3 dropped" in markdown
        assert "markdownlint-disable-line MD026" in markdown

    def test_a_left_out_page_has_no_marker_in_the_markers_markdown(self, tmp_path):
        markdown = _markdown(tmp_path, _document(), OutputProfile.MARKERS)
        assert MARKER.format(reader=6, pdf=6) not in markdown


class TestStripping:
    """The clean markdown is the annotated one without its comments, and the markers
    one without the others: the rule that takes them away is the converter's."""

    @pytest.mark.parametrize("profile", [OutputProfile.CLEAN, OutputProfile.MARKERS])
    def test_the_annotated_markdown_gives_the_markdown_of_a_poorer_profile(
        self, tmp_path, profile
    ):
        document = _document()
        annotated = _markdown(tmp_path, document, OutputProfile.ANNOTATED)
        assert profile.strip(annotated) == _markdown(tmp_path, document, profile)

    def test_the_markers_markdown_gives_the_clean_one(self, tmp_path):
        document = _document()
        markers = _markdown(tmp_path, document, OutputProfile.MARKERS)
        assert OutputProfile.CLEAN.strip(markers) == _markdown(
            tmp_path, document, OutputProfile.CLEAN
        )

    def test_the_annotated_profile_takes_nothing_away(self, tmp_path):
        annotated = _markdown(tmp_path, _document(), OutputProfile.ANNOTATED)
        assert OutputProfile.ANNOTATED.strip(annotated) == annotated

    @pytest.mark.parametrize(
        "annotated, clean",
        [
            ("A word <!-- c --> and more.", "A word and more."),
            ("<!-- c --> Starts a line.", "Starts a line."),
            ("Ends a line. <!-- c -->", "Ends a line."),
            ("## Header.<!-- c -->", "## Header."),
            ("One.\n\n<!-- c -->\n\nTwo.", "One.\n\nTwo."),
            ("One.\n\n<!-- c -->\n<!-- d -->\n\nTwo.", "One.\n\nTwo."),
            ("One\n<!-- c -->\nstill one.", "One still one."),
            ("> One\n> <!-- c -->\n> still one.", "> One still one."),
            ("One\n<!-- c -->\nstill <!-- d --> one.", "One still one."),
            ("- item\n  <!-- c -->\n  more", "- item more"),
            ("- a\n\n<!-- c -->\n  <!-- d -->\n- b", "- a\n- b"),
            ("- a\n  <!-- c -->\n- b", "- a\n- b"),
            (
                "Line one.\n<!-- c -->\n10. Numbered line.",
                "Line one.\n10. Numbered line.",
            ),
        ],
    )
    def test_each_place_a_comment_can_stand(self, annotated, clean):
        assert OutputProfile.CLEAN.strip(annotated) == clean
