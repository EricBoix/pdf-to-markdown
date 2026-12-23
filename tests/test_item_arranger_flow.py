"""ImplicitListItemArranger on the flow: the paragraphs that hold several items
are cut, those that go on with the item above are merged into it, and the records
keep their anchors where they can."""

import pytest

from pdf_to_markdown import (
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    Document,
    ImplicitListAnnotator,
    ImplicitListEnumeratedDeclaration,
    ImplicitListGluedItemsDeclaration,
    ImplicitListItemArranger,
    ImplicitListMarkerBasedDeclaration,
    MesoChapter,
    PageLayout,
    PageRecord,
    Paragraph,
    Sentence,
    Table,
    TopLevelChapter,
    TreeBuilder,
)

from .fixtures.flow_reader import FlowReader
from .fixtures.outline import _position

PAGE_ONE = PageLayout(1, 0)
PAGE_TWO = PageLayout(2, 1)


def _paragraph(cls, layout, *texts, one_line=False):
    paragraph = cls(layout)
    for text in texts:
        paragraph.add_sublevel(Sentence(text, layout))
    paragraph.is_one_printed_line = one_line
    return paragraph


def _chapter(*sublevels):
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PAGE_ONE
    for sublevel in sublevels:
        chapter.add_sublevel(sublevel)
    document = Document("Test")
    document.add_chapter(chapter)
    return document


def _glued():
    return Paragraph, [
        ImplicitListGluedItemsDeclaration(
            "authors", ("Ann Smith", "Bob Jones", "Cy Brown"), (0, 1)
        )
    ]


AUTHORS = (
    "Ann Smith is a teacher.",
    "She writes.",
    "Bob Jones is a doctor.",
    "He runs.",
)


def _a_paragraph_holding_two_items():
    return _chapter(
        _paragraph(Paragraph, PAGE_ONE, "Intro."),
        _paragraph(Paragraph, PAGE_ONE, *AUTHORS),
        _paragraph(Paragraph, PAGE_TWO, "Cy Brown is a cook."),
        _paragraph(Paragraph, PAGE_TWO, "Outro."),
    ), [
        ImplicitListGluedItemsDeclaration(
            "authors", ("Ann Smith", "Bob Jones", "Cy Brown"), (0, 1)
        )
    ]


def _a_paragraph_holding_three_items():
    return _chapter(
        _paragraph(
            Paragraph, PAGE_ONE, "Ann one.", "Bob two.", "Cy three.", "More about Cy."
        ),
        _paragraph(Paragraph, PAGE_TWO, "Cy last"),
    ), [ImplicitListGluedItemsDeclaration("trio", ("Ann", "Bob", "Cy"), (0, 1))]


def _a_declaration_that_does_not_glue():
    return _chapter(
        _paragraph(Paragraph, PAGE_ONE, "Intro."),
        _paragraph(Paragraph, PAGE_ONE, *AUTHORS),
        _paragraph(Paragraph, PAGE_TWO, "Cy Brown is a cook."),
    ), [
        ImplicitListEnumeratedDeclaration(
            "authors", ("Ann Smith", "Bob Jones", "Cy Brown"), (0, 1)
        )
    ]


def _labelled_items_with_continuations():
    return _chapter(
        _paragraph(Paragraph, PAGE_ONE, "(A) first line of the item,", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "  Second line of the item.", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "(B) another item", one_line=True),
        _paragraph(Paragraph, PAGE_TWO, "with a wrapped line.", one_line=True),
        _paragraph(Paragraph, PAGE_TWO, "Running text that is no list."),
    ), [ImplicitListMarkerBasedDeclaration("labels", (r"\([A-Z]\) ",), None, True)]


def _a_box_item_and_a_paragraph_continuation():
    return _chapter(
        _paragraph(BoxParagraph, PAGE_ONE, "(A) boxed item", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "continued here", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "(B) plain item", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "continued again", one_line=True),
    ), [ImplicitListMarkerBasedDeclaration("labels", (r"\([A-Z]\) ",), None, True)]


def _a_table_between_the_items():
    return _chapter(
        _paragraph(Paragraph, PAGE_ONE, "(A) first", one_line=True),
        Table(PAGE_ONE, "Table", None, True, [["a", "b"]]),
        _paragraph(Paragraph, PAGE_ONE, "continued after the table", one_line=True),
    ), [ImplicitListMarkerBasedDeclaration("labels", (r"\([A-Z]\) ",), None, True)]


def _a_blockquote_and_a_caption_among_the_items():
    return _chapter(
        _paragraph(Paragraph, PAGE_ONE, "(A) first", one_line=True),
        _paragraph(BlockQuoteParagraph, PAGE_ONE, "A quote", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "(B) second", one_line=True),
        _paragraph(CaptionParagraph, PAGE_ONE, "A legend", one_line=True),
        _paragraph(Paragraph, PAGE_ONE, "continued", one_line=True),
    ), [ImplicitListMarkerBasedDeclaration("labels", (r"\([A-Z]\) ",), None, True)]


def _in_sub_chapters():
    document = _chapter(_paragraph(Paragraph, PAGE_ONE, "Top intro."))
    chapter = document.get_chapters()[0]
    section = MesoChapter("Section", depth=2, label="Section")
    section.page_layout = PAGE_ONE
    section.add_sublevel(_paragraph(Paragraph, PAGE_ONE, *AUTHORS))
    section.add_sublevel(_paragraph(Paragraph, PAGE_TWO, "Cy Brown is a cook."))
    chapter.add_sublevel(section)
    chapter.add_sublevel(_paragraph(Paragraph, PAGE_TWO, "Back in the chapter."))
    return document, [
        ImplicitListGluedItemsDeclaration(
            "authors", ("Ann Smith", "Bob Jones", "Cy Brown"), (0, 1)
        )
    ]


def _a_document_with_no_list():
    return (
        _chapter(
            _paragraph(Paragraph, PAGE_ONE, "One."),
            _paragraph(Paragraph, PAGE_ONE, "Two."),
        ),
        [],
    )


SCENARIOS = [
    _a_paragraph_holding_two_items,
    _a_paragraph_holding_three_items,
    _a_declaration_that_does_not_glue,
    _labelled_items_with_continuations,
    _a_box_item_and_a_paragraph_continuation,
    _a_table_between_the_items,
    _a_blockquote_and_a_caption_among_the_items,
    _in_sub_chapters,
    _a_document_with_no_list,
]


def _records_anchored_to_every_paragraph(document):
    """A record whose anchor is each element of the document in turn (before and
    after), to follow what happens to the anchors."""
    elements = []

    def walk(level):
        for sublevel in level.get_sublevels() or []:
            elements.append(sublevel)
            if hasattr(sublevel, "depth"):
                walk(sublevel)

    walk(document)
    return [
        PageRecord.dropped_element(PAGE_ONE, f"note {index}", element, elements[0])
        for index, element in enumerate(elements)
    ]


def _anchors(document, records):
    return [
        (
            record.note,
            _where(document, record.before),
            _where(document, record.after),
        )
        for record in records
    ]


def _where(document, element):
    try:
        return _position(document, element)
    except ValueError:
        return "gone"


def _on_the_flow(make_document):
    document, declarations = make_document()
    records = _records_anchored_to_every_paragraph(document)
    flow = ImplicitListItemArranger(ImplicitListAnnotator(declarations)).arrange(
        FlowReader.read(document, records)
    )
    return document, TreeBuilder.fill(document, flow)


def _left(level):
    """What a level holds: the name of a level and what it holds, the class and the
    text of a paragraph."""
    left = []
    for sublevel in level.get_sublevels() or []:
        if hasattr(sublevel, "depth"):
            left.append((sublevel.name, _left(sublevel)))
        elif hasattr(sublevel, "get_sentences"):
            left.append(
                (
                    type(sublevel).__name__,
                    " ".join(
                        sentence.text for sentence in sublevel.get_sentences() or []
                    ),
                )
            )
        else:
            left.append((type(sublevel).__name__, ""))
    return left


def _paragraphs(*texts, kind="Paragraph"):
    return [(kind, text) for text in texts]


# (the scenario, what is left, the anchors told as (the note, the position of its
# "before", of its "after") after the arranging; "gone" is an anchor whose block was
# merged into another; the notes are numbered as the elements they were anchored to
# before the arranging, the chapter being the first)
SCENARIOS = [
    (
        _a_paragraph_holding_two_items,
        _paragraphs(
            "Intro.",
            "Ann Smith is a teacher. She writes.",
            "Bob Jones is a doctor. He runs.",
            "Cy Brown is a cook.",
            "Outro.",
        ),
        [
            ("note 0", 0, 0),
            ("note 1", 1, 0),
            ("note 2", 2, 0),
            ("note 3", 4, 0),
            ("note 4", 5, 0),
        ],
    ),
    (
        _a_paragraph_holding_three_items,
        _paragraphs("Ann one.", "Bob two.", "Cy three. More about Cy.", "Cy last"),
        [("note 0", 0, 0), ("note 1", 1, 0), ("note 2", 4, 0)],
    ),
    (
        _a_declaration_that_does_not_glue,
        _paragraphs(
            "Intro.",
            "Ann Smith is a teacher. She writes. Bob Jones is a doctor. He runs.",
            "Cy Brown is a cook.",
        ),
        [("note 0", 0, 0), ("note 1", 1, 0), ("note 2", 2, 0), ("note 3", 3, 0)],
    ),
    (
        _labelled_items_with_continuations,
        _paragraphs(
            "(A) first line of the item, Second line of the item.",
            "(B) another item with a wrapped line.",
            "Running text that is no list.",
        ),
        [
            ("note 0", 0, 0),
            ("note 1", 1, 0),
            ("note 2", "gone", 0),
            ("note 3", 2, 0),
            ("note 4", "gone", 0),
            ("note 5", 3, 0),
        ],
    ),
    (
        _a_box_item_and_a_paragraph_continuation,
        [
            ("BoxParagraph", "(A) boxed item"),
            ("Paragraph", "continued here"),
            ("Paragraph", "(B) plain item continued again"),
        ],
        [
            ("note 0", 0, 0),
            ("note 1", 1, 0),
            ("note 2", 2, 0),
            ("note 3", 3, 0),
            ("note 4", "gone", 0),
        ],
    ),
    (
        _a_table_between_the_items,
        [
            ("Paragraph", "(A) first"),
            ("Table", ""),
            ("Paragraph", "continued after the table"),
        ],
        [("note 0", 0, 0), ("note 1", 1, 0), ("note 2", 2, 0), ("note 3", 3, 0)],
    ),
    (
        _a_blockquote_and_a_caption_among_the_items,
        [
            ("Paragraph", "(A) first"),
            ("BlockQuoteParagraph", "A quote"),
            ("Paragraph", "(B) second"),
            ("CaptionParagraph", "A legend"),
            ("Paragraph", "continued"),
        ],
        [(f"note {index}", index, 0) for index in range(6)],
    ),
    (
        _in_sub_chapters,
        [
            ("Paragraph", "Top intro."),
            (
                "Section",
                _paragraphs(
                    "Ann Smith is a teacher. She writes.",
                    "Bob Jones is a doctor. He runs.",
                    "Cy Brown is a cook.",
                ),
            ),
            ("Paragraph", "Back in the chapter."),
        ],
        [
            ("note 0", 0, 0),
            ("note 1", 1, 0),
            ("note 2", 2, 0),
            ("note 3", 3, 0),
            ("note 4", 5, 0),
            ("note 5", 6, 0),
        ],
    ),
    (
        _a_document_with_no_list,
        _paragraphs("One.", "Two."),
        [("note 0", 0, 0), ("note 1", 1, 0), ("note 2", 2, 0)],
    ),
]


@pytest.mark.parametrize("make_document, left, anchors", SCENARIOS)
def test_the_paragraphs_are_cut_and_merged_and_the_anchors_follow(
    make_document, left, anchors
):
    document, records = _on_the_flow(make_document)
    assert _left(document) == [("Chapter", left)]
    assert _anchors(document, records) == anchors


def test_the_flow_given_is_left_as_it_is():
    document, declarations = _a_paragraph_holding_two_items()
    flow = FlowReader.read(document)
    ImplicitListItemArranger(ImplicitListAnnotator(declarations)).arrange(flow)
    assert flow == FlowReader.read(_a_paragraph_holding_two_items()[0])


def test_the_first_part_of_a_cut_paragraph_keeps_its_id_and_the_others_are_new():
    document, declarations = _a_paragraph_holding_two_items()
    flow = FlowReader.read(document)
    arranged = ImplicitListItemArranger(ImplicitListAnnotator(declarations)).arrange(
        flow
    )
    old_ids = [block.id for block in flow.blocks]
    new_ids = [block.id for block in arranged.blocks]
    assert new_ids[:3] == old_ids[:3]
    assert len(set(new_ids)) == len(new_ids)
    assert max(new_ids) > max(old_ids)
