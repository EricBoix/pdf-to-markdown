"""End-to-end pipeline on a book of three levels of chapters.

The 5-page fixture PDF (see generate_pdf.make_section_fixture_pdf) is run through
a Document whose part is broken into numbered chapters, each chapter into
sections, each section into paragraphs and sentences. The text of a chapter goes
on from one page to the next: in the section that is open, or in a section that
a later page names, or after a section name that ends a page.
"""

import pytest

from pdf_to_markdown import MesoChapter, OutputProfile, Paragraph, TopLevelChapter

from .fixtures.fixture_structural_info import build_section_fixture_document
from .fixtures.generate_pdf import make_section_fixture_pdf


@pytest.fixture
def section_document(tmp_path):
    pdf_path = tmp_path / "section_fixture.pdf"
    make_section_fixture_pdf(str(pdf_path))
    return build_section_fixture_document(str(pdf_path))


def _sentences_of(level):
    return [
        sentence.text
        for paragraph in level.get_sublevels()
        if isinstance(paragraph, Paragraph)
        for sentence in paragraph.get_sentences()
    ]


def _outline(level):
    """The names of the levels, nested, and the sentences of the paragraphs that a
    level holds directly."""
    meso_chapters = [
        sublevel
        for sublevel in level.get_sublevels() or []
        if isinstance(sublevel, MesoChapter)
    ]
    outline = {"name": level.name}
    sentences = _sentences_of(level) if level.get_sublevels() else []
    if sentences:
        outline["sentences"] = sentences
    if meso_chapters:
        outline["sublevels"] = [
            _outline(meso_chapter) for meso_chapter in meso_chapters
        ]
    return outline


def test_the_part_holds_the_chapters_that_hold_the_sections(section_document):
    (part,) = section_document.get_chapters()
    assert isinstance(part, TopLevelChapter)
    assert _outline(part) == {
        "name": "Part One",
        "sublevels": [
            {
                "name": "Alpha",
                "sentences": ["Alpha introduction."],
                "sublevels": [
                    {
                        "name": "Red",
                        "sentences": [
                            "Red text on page one.",
                            "Red text on page two.",
                        ],
                    },
                    {
                        "name": "Blue",
                        "sentences": [
                            "Blue text on page two.",
                            "Blue text on page three.",
                        ],
                    },
                    {"name": "Green", "sentences": ["Green text on page four."]},
                ],
            },
            {
                "name": "Beta",
                "sentences": ["Beta introduction."],
                "sublevels": [
                    {"name": "Violet", "sentences": ["Violet text on page four."]},
                ],
            },
        ],
    }


def test_the_levels_know_their_depth_and_their_label(section_document):
    (part,) = section_document.get_chapters()
    alpha, beta = part.get_sublevels()
    red = alpha.get_sublevels()[1]
    assert [(level.depth, level.label) for level in (part, alpha, beta, red)] == [
        (1, "Part"),
        (2, "Chapter"),
        (2, "Chapter"),
        (3, "Section"),
    ]
    assert [sublevel.reference.text for sublevel in part.get_sublevels()] == [
        "1.1",
        "1.2",
    ]


def test_the_levels_that_end_together_leave_a_single_blank_line(
    section_document, tmp_path
):
    """The last section of the last chapter of the part ends three levels at once:
    their newlines must not stack (markdownlint rule MD012), and each level is
    written one header level deeper than the one that holds it."""
    markdown_path = tmp_path / "section_fixture.md"
    section_document.to_markdown(str(markdown_path), OutputProfile.CLEAN)
    markdown = markdown_path.read_text()
    assert "\n\n\n" not in markdown
    headers = [line for line in markdown.split("\n") if line.startswith("#")]
    assert headers == [
        "# Fixture Document",
        "## Part One",
        "### Alpha",
        "#### Red",
        "#### Blue",
        "#### Green",
        "### Beta",
        "#### Violet",
    ]


def test_a_section_named_at_the_end_of_a_page_is_on_that_page(section_document):
    """Rule LevelIsOnItsPrintedPage: the name of Green is printed on page 3 (the
    fourth page), whereas its text starts on the next one."""
    (part,) = section_document.get_chapters()
    green = part.get_sublevels()[0].get_sublevels()[-1]
    assert green.name == "Green"
    assert green.page_layout.page_number == 3
    assert [
        sentence.page_layout.page_number
        for paragraph in green.get_sublevels()
        for sentence in paragraph.get_sentences()
    ] == [4]
