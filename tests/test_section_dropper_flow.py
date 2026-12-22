"""SectionDropper on the flow: the sections that the book designates are dropped
with what they hold, and each leaves a record where it stood."""

import logging

import pytest

from pdf_to_markdown import (
    ConverterError,
    Document,
    FlowReader,
    MesoChapter,
    PageLayout,
    Paragraph,
    SectionDropper,
    Sentence,
    TopLevelChapter,
    TreeBuilder,
)

from .fixtures.outline import _outline


class _Info:
    """The part of a structural information that the dropper reads."""

    def __init__(self, *titles):
        self.dropped_sections = list(titles)

    def is_section_dropped(self, name):
        return name.casefold() in {title.casefold() for title in self.dropped_sections}


def _paragraph(text, page_number):
    layout = PageLayout(page_number, page_number - 1)
    paragraph = Paragraph(layout)
    paragraph.add_sublevel(Sentence(text, layout))
    return paragraph


def _chapter(name, page_number, *sublevels):
    chapter = TopLevelChapter(name)
    chapter.page_layout = PageLayout(page_number, page_number - 1)
    for sublevel in sublevels:
        chapter.add_sublevel(sublevel)
    return chapter


def _section(name, page_number, depth, *sublevels):
    section = MesoChapter(name, depth=depth, label="Section")
    section.page_layout = PageLayout(page_number, page_number - 1)
    for sublevel in sublevels:
        section.add_sublevel(sublevel)
    return section


def _document(*chapters):
    document = Document("Test")
    for chapter in chapters:
        document.add_chapter(chapter)
    return document


# Each scenario builds the same document anew: the dropper changes what it is given
def _middle_chapter():
    return _document(
        _chapter("First", 1, _paragraph("One.", 1)),
        _chapter("Shared title", 2, _paragraph("Two.", 2)),
        _chapter("Last", 3, _paragraph("Three.", 3)),
    )


def _first_chapter():
    return _document(
        _chapter("Shared title", 1, _paragraph("One.", 1)),
        _chapter("Last", 2, _paragraph("Two.", 2)),
    )


def _last_chapter():
    return _document(
        _chapter("First", 1, _paragraph("One.", 1)),
        _chapter("shared TITLE", 2, _paragraph("Two.", 2)),
    )


def _only_chapter():
    return _document(_chapter("Shared title", 1, _paragraph("One.", 1)))


def _nested_sections():
    return _document(
        _chapter(
            "First",
            1,
            _paragraph("Intro.", 1),
            _section("Keep", 1, 2, _paragraph("Kept.", 1)),
            _section(
                "Shared title",
                2,
                2,
                _paragraph("Dropped.", 2),
                _section("Inside", 2, 3, _paragraph("Dropped too.", 2)),
            ),
            _section("Also kept", 3, 2, _paragraph("Kept again.", 3)),
        ),
        _chapter("Second", 4, _paragraph("Four.", 4)),
    )


def _two_adjacent_sections():
    return _document(
        _chapter(
            "First",
            1,
            _section("Before", 1, 2, _paragraph("Kept.", 1)),
            _section("Shared title", 2, 2, _paragraph("Dropped.", 2)),
            _section("Other title", 3, 2, _paragraph("Dropped.", 3)),
            _section("After", 4, 2, _paragraph("Kept.", 4)),
        ),
    )


def _a_paragraph_stays_after(depth_of_the_dropped=2):
    return _document(
        _chapter(
            "First",
            1,
            _section("Shared title", 1, depth_of_the_dropped, _paragraph("Gone.", 1)),
            _paragraph("Stays.", 2),
        ),
    )


def _the_dropped_one_has_no_page():
    dropped = _chapter("Shared title", 2, _paragraph("Two.", 2))
    dropped.page_layout = None
    return _document(_chapter("First", 1, _paragraph("One.", 1)), dropped)


def _position(document, element):
    """The position of an element in the reading order of the document."""
    elements = []

    def walk(level):
        for sublevel in level.get_sublevels() or []:
            elements.append(sublevel)
            if hasattr(sublevel, "depth"):
                walk(sublevel)

    walk(document)
    return None if element is None else elements.index(element)


def _on_the_flow(make_document, info):
    document = make_document()
    flow = SectionDropper(info).drop(FlowReader.read(document))
    return document, TreeBuilder.fill(document, flow)


def _told(document, records):
    return [
        (
            record.note,
            record.page_layout.page_number,
            _position(document, record.before),
            _position(document, record.after),
        )
        for record in records
    ]


def _names(level):
    """The names of the levels under a level, and the first sentence of its
    paragraphs, nested as the levels are."""
    names = []
    for sublevel in level.get_sublevels() or []:
        if hasattr(sublevel, "depth"):
            names.append((sublevel.name, _names(sublevel)))
        else:
            names.append(sublevel.get_sentences()[0].text)
    return names


def _titles_of(document):
    titles = set()

    def walk(level):
        for sublevel in level.get_sublevels() or []:
            if hasattr(sublevel, "depth"):
                titles.add(sublevel.name.casefold())
                walk(sublevel)

    walk(document)
    return titles


def _info_for(make_document):
    """The titles that the scenario holds among the ones to drop."""
    info = _Info("Shared title", "Other title")
    info.dropped_sections = [
        title
        for title in info.dropped_sections
        if title.casefold() in _titles_of(make_document())
    ]
    return info


# (the scenario, what is left, the records told as (note, pdf page index, the
# position of the element after which the section stood, of the one before which))
# where "position" is the one in the reading order of what is left
SCENARIOS = [
    (
        _middle_chapter,
        [("First", ["One."]), ("Last", ["Three."])],
        [("section dropped: 'Shared title'", 1, 2, 0)],
    ),
    (
        _first_chapter,
        [("Last", ["Two."])],
        [("section dropped: 'Shared title'", 0, 0, None)],
    ),
    (
        _last_chapter,
        [("First", ["One."])],
        [("section dropped: 'shared TITLE'", 1, None, 0)],
    ),
    (_only_chapter, [], []),
    (
        _nested_sections,
        [
            (
                "First",
                [
                    "Intro.",
                    ("Keep", ["Kept."]),
                    ("Also kept", ["Kept again."]),
                ],
            ),
            ("Second", ["Four."]),
        ],
        [("section dropped: 'Shared title'", 1, 4, 2)],
    ),
    (
        _two_adjacent_sections,
        [("First", [("Before", ["Kept."]), ("After", ["Kept."])])],
        [
            ("section dropped: 'Shared title'", 1, 3, 1),
            ("section dropped: 'Other title'", 2, 3, 1),
        ],
    ),
    (
        _a_paragraph_stays_after,
        [("First", ["Stays."])],
        [("section dropped: 'Shared title'", 0, 1, None)],
    ),
    (_the_dropped_one_has_no_page, [("First", ["One."])], []),
]
# The scenarios whose section cannot be noted: nothing stands around it, or its
# page is not known
NOT_NOTED = (_only_chapter, _the_dropped_one_has_no_page)


@pytest.mark.parametrize("make_document, left, told", SCENARIOS)
def test_the_sections_are_dropped_and_noted_where_they_stood(make_document, left, told):
    document, records = _on_the_flow(make_document, _info_for(make_document))
    assert _names(document) == left
    assert _told(document, records) == told


@pytest.mark.parametrize("make_document, left, told", SCENARIOS)
def test_a_section_that_cannot_be_noted_is_warned_about(
    make_document, left, told, caplog
):
    caplog.set_level(logging.WARNING, logger="pdf_to_markdown")
    _on_the_flow(make_document, _info_for(make_document))
    assert ("cannot be placed" in caplog.text) == (make_document in NOT_NOTED)


def test_a_designated_title_that_no_heading_carries_raises():
    with pytest.raises(ConverterError, match="No such section"):
        _on_the_flow(_middle_chapter, _Info("No such section"))


def test_a_title_that_only_a_dropped_section_holds_is_not_found():
    with pytest.raises(ConverterError, match="Inside"):
        _on_the_flow(_nested_sections, _Info("Shared title", "Inside"))


def test_the_flow_given_is_left_as_it_is():
    flow = FlowReader.read(_middle_chapter())
    SectionDropper(_Info("Shared title")).drop(flow)
    assert flow == FlowReader.read(_middle_chapter())


def test_the_records_that_the_flow_held_come_first():
    document = _middle_chapter()
    flow = FlowReader.read(document)
    dropped = SectionDropper(_Info("Shared title")).drop(flow)
    assert dropped.page_records[: len(flow.page_records)] == flow.page_records
    assert len(dropped.page_records) == len(flow.page_records) + 1
