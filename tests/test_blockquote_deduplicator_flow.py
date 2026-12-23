"""BlockquoteDeduplicator on the flow: a blockquote that repeats whole sentences of
a paragraph is dropped, and leaves a record where it stood."""

import pytest

from pdf_to_markdown import (
    BlockQuoteParagraph,
    BlockquoteDeduplicator,
    BoxParagraph,
    Document,
    MesoChapter,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
    TreeBuilder,
)
from pdf_to_markdown.typo_rules import BlockquoteRepeatingParagraphIsDropped

from .fixtures.flow_reader import FlowReader
from .fixtures.outline import _position


def _paragraph(cls, page_number, *texts):
    layout = PageLayout(page_number, page_number - 1)
    paragraph = cls(layout)
    for text in texts:
        paragraph.add_sublevel(Sentence(text, layout))
    return paragraph


def _chapter(*sublevels):
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PageLayout(1, 0)
    for sublevel in sublevels:
        chapter.add_sublevel(sublevel)
    document = Document("Test")
    document.add_chapter(chapter)
    return document


def _same_page():
    return _chapter(
        _paragraph(Paragraph, 1, "Before."),
        _paragraph(Paragraph, 1, "The text. It repeats."),
        _paragraph(BlockQuoteParagraph, 1, "The text. It repeats."),
        _paragraph(Paragraph, 1, "After."),
    )


def _sentences_in_the_middle():
    return _chapter(
        _paragraph(Paragraph, 1, "One.", "Two.", "Three.", "Four."),
        _paragraph(BlockQuoteParagraph, 1, "Two. Three."),
    )


def _the_page_before_and_the_page_after():
    return _chapter(
        _paragraph(Paragraph, 1, "On the first page."),
        _paragraph(BlockQuoteParagraph, 2, "On the first page."),
        _paragraph(BlockQuoteParagraph, 2, "On the third page."),
        _paragraph(Paragraph, 3, "On the third page."),
    )


def _two_pages_away():
    return _chapter(
        _paragraph(Paragraph, 1, "Too far."),
        _paragraph(BlockQuoteParagraph, 3, "Too far."),
    )


def _not_whole_sentences():
    return _chapter(
        _paragraph(Paragraph, 1, "A longer sentence that holds the quote."),
        _paragraph(BlockQuoteParagraph, 1, "the quote"),
    )


def _two_adjacent_blockquotes():
    return _chapter(
        _paragraph(Paragraph, 1, "Kept before."),
        _paragraph(BlockQuoteParagraph, 1, "Repeated one."),
        _paragraph(BlockQuoteParagraph, 1, "Repeated two."),
        _paragraph(Paragraph, 1, "Repeated one.", "Repeated two."),
        _paragraph(Paragraph, 1, "Kept after."),
    )


def _only_child():
    document = _chapter(_paragraph(Paragraph, 1, "Alone."))
    other = TopLevelChapter("Other")
    other.page_layout = PageLayout(1, 0)
    other.add_sublevel(_paragraph(BlockQuoteParagraph, 1, "Alone."))
    document.add_chapter(other)
    return document


def _first_and_last_children():
    return _chapter(
        _paragraph(BlockQuoteParagraph, 1, "Run text."),
        _paragraph(Paragraph, 1, "Run text.", "More."),
        _paragraph(BlockQuoteParagraph, 1, "More."),
    )


def _a_box_and_a_blockquote_are_compared_differently():
    return _chapter(
        _paragraph(BoxParagraph, 1, "In a box."),
        _paragraph(BlockQuoteParagraph, 1, "In a box."),
        _paragraph(BlockQuoteParagraph, 1, "Quoted twice."),
        _paragraph(BlockQuoteParagraph, 1, "Quoted twice."),
    )


def _in_a_sub_chapter():
    document = Document("Test")
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PageLayout(1, 0)
    first = MesoChapter("First", depth=2, label="Section")
    first.page_layout = PageLayout(1, 0)
    first.add_sublevel(_paragraph(Paragraph, 1, "Nested text."))
    first.add_sublevel(_paragraph(BlockQuoteParagraph, 1, "Nested text."))
    second = MesoChapter("Second", depth=2, label="Section")
    second.page_layout = PageLayout(2, 1)
    second.add_sublevel(_paragraph(Paragraph, 2, "Elsewhere."))
    chapter.add_sublevel(first)
    chapter.add_sublevel(second)
    document.add_chapter(chapter)
    return document


def _empty_things_are_left_alone():
    return _chapter(
        _paragraph(Paragraph, 1),
        _paragraph(BlockQuoteParagraph, 1),
        _paragraph(Paragraph, 1, "Text."),
    )


def _on_the_flow(make_document, rule):
    document = make_document()
    flow = BlockquoteDeduplicator(rule).drop(FlowReader.read(document))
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


def _left(level):
    """What a level holds: the name of a level and what it holds, the kind and the
    text of a paragraph."""
    left = []
    for sublevel in level.get_sublevels() or []:
        if hasattr(sublevel, "depth"):
            left.append((sublevel.name, _left(sublevel)))
        else:
            left.append(
                (
                    type(sublevel).__name__,
                    " ".join(
                        sentence.text for sentence in sublevel.get_sentences() or []
                    ),
                )
            )
    return left


NOTE = "redundant quote removed"

# (the scenario, what is left, the records told as (note, pdf page index, the
# position of the element that follows the blockquote, of the one that precedes
# it)), the positions being those of the reading order of what is left
SCENARIOS = [
    (
        _same_page,
        [
            (
                "Chapter",
                [
                    ("Paragraph", "Before."),
                    ("Paragraph", "The text. It repeats."),
                    ("Paragraph", "After."),
                ],
            )
        ],
        [(NOTE, 0, 3, 2)],
    ),
    (
        _sentences_in_the_middle,
        [("Chapter", [("Paragraph", "One. Two. Three. Four.")])],
        [(NOTE, 0, None, 1)],
    ),
    (
        _the_page_before_and_the_page_after,
        [
            (
                "Chapter",
                [
                    ("Paragraph", "On the first page."),
                    ("Paragraph", "On the third page."),
                ],
            )
        ],
        [(NOTE, 1, 2, 1), (NOTE, 1, 2, 1)],
    ),
    (
        _two_pages_away,
        [("Chapter", [("Paragraph", "Too far."), ("BlockQuoteParagraph", "Too far.")])],
        [],
    ),
    (
        _not_whole_sentences,
        [
            (
                "Chapter",
                [
                    ("Paragraph", "A longer sentence that holds the quote."),
                    ("BlockQuoteParagraph", "the quote"),
                ],
            )
        ],
        [],
    ),
    (
        _two_adjacent_blockquotes,
        [
            (
                "Chapter",
                [
                    ("Paragraph", "Kept before."),
                    ("Paragraph", "Repeated one. Repeated two."),
                    ("Paragraph", "Kept after."),
                ],
            )
        ],
        [(NOTE, 0, 2, 1), (NOTE, 0, 2, 1)],
    ),
    (
        _only_child,
        [("Chapter", [("Paragraph", "Alone.")]), ("Other", [])],
        [(NOTE, 0, None, None)],
    ),
    (
        _first_and_last_children,
        [("Chapter", [("Paragraph", "Run text. More.")])],
        [(NOTE, 0, 1, None), (NOTE, 0, None, 1)],
    ),
    (
        _a_box_and_a_blockquote_are_compared_differently,
        [
            (
                "Chapter",
                [
                    ("BoxParagraph", "In a box."),
                    ("BlockQuoteParagraph", "Quoted twice."),
                    ("BlockQuoteParagraph", "Quoted twice."),
                ],
            )
        ],
        [(NOTE, 0, 2, 1)],
    ),
    (
        _in_a_sub_chapter,
        [
            (
                "Chapter",
                [
                    ("First", [("Paragraph", "Nested text.")]),
                    ("Second", [("Paragraph", "Elsewhere.")]),
                ],
            )
        ],
        [(NOTE, 0, None, 2)],
    ),
    (
        _empty_things_are_left_alone,
        [
            (
                "Chapter",
                [
                    ("Paragraph", ""),
                    ("BlockQuoteParagraph", ""),
                    ("Paragraph", "Text."),
                ],
            )
        ],
        [],
    ),
]


@pytest.mark.parametrize("make_document, left, told", SCENARIOS)
def test_the_blockquotes_that_repeat_a_paragraph_are_dropped_and_noted(
    make_document, left, told
):
    document, records = _on_the_flow(
        make_document, BlockquoteRepeatingParagraphIsDropped()
    )
    assert _left(document) == left
    assert _told(document, records) == told


def test_without_the_rule_nothing_is_dropped():
    document = _same_page()
    flow = FlowReader.read(document)
    assert BlockquoteDeduplicator().drop(flow) is flow


def test_the_flow_given_is_left_as_it_is():
    flow = FlowReader.read(_same_page())
    BlockquoteDeduplicator(BlockquoteRepeatingParagraphIsDropped()).drop(flow)
    assert flow == FlowReader.read(_same_page())


def test_the_records_that_the_flow_held_come_first():
    flow = FlowReader.read(_same_page())
    first = BlockquoteDeduplicator(BlockquoteRepeatingParagraphIsDropped()).drop(flow)
    second = BlockquoteDeduplicator(BlockquoteRepeatingParagraphIsDropped()).drop(
        FlowReader.read(_same_page())
    )
    assert first.page_records[: len(flow.page_records)] == flow.page_records
    assert len(second.page_records) == len(flow.page_records) + 1
