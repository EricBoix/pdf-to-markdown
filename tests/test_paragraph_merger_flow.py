"""ParagraphMerger on the flow: the blocks that a page break cut in two are
merged, and what the tree version did (the tree, the anchors of the records, the
warnings) is what the flow version does."""

import logging

import pytest

from pdf_to_markdown import (
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    Document,
    ExtractedPage,
    MesoChapter,
    PageLayout,
    PageRecord,
    Paragraph,
    ParagraphMerger,
    Sentence,
    StructuralInfoBase,
    Table,
    TopLevelChapter,
    TreeBuilder,
)

from pdf_to_markdown.typo_rules import NumberedItemStartingAPageIsNotAContinuation

from .fixtures.flow_reader import FlowReader
from .fixtures.flow_of import merged
from .fixtures.fixture_structural_info import DeclaresTheMergeRules
from .fixtures.outline import _position, leaves_in_reading_order


class _StructuralInfo(DeclaresTheMergeRules, StructuralInfoBase):
    total_page_number = 4

    def __init__(self, pages_info=None, new_chapter_pages=()):
        super().__init__()
        self._declared_pages_info = pages_info if pages_info is not None else {}
        self._new_chapter_pages = new_chapter_pages

    @property
    def pages_info(self) -> dict:
        return self._declared_pages_info

    def holds_new_chapter(self, page_number):
        return page_number in self._new_chapter_pages


def _layout(page_number):
    return PageLayout(page_number + 1, page_number)


def _paragraph(cls, page_number, *texts):
    paragraph = cls(_layout(page_number))
    for text in texts:
        paragraph.add_sublevel(Sentence(text, _layout(page_number)))
    return paragraph


def _chapter(name, page_numbers, *sublevels):
    chapter = TopLevelChapter(name)
    chapter.page_layout = _layout(page_numbers[0])
    for page_number in page_numbers:
        chapter.add_page(ExtractedPage(page_number, _layout(page_number), None))
    for sublevel in sublevels:
        chapter.add_sublevel(sublevel)
    return chapter


def _document(*chapters):
    document = Document("Test")
    for chapter in chapters:
        document.add_chapter(chapter)
    return document


def _a_blockquote_cut_by_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "Before."),
            _paragraph(BlockQuoteParagraph, 1, "Many minds work.", "The conscious"),
            _paragraph(BlockQuoteParagraph, 2, "mind lets them cooperate.", "End."),
            _paragraph(Paragraph, 2, "After."),
        )
    )


def _a_complete_blockquote():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(BlockQuoteParagraph, 1, "The mind is calm."),
            _paragraph(BlockQuoteParagraph, 2, "Another quote follows."),
        )
    )


def _a_blockquote_then_running_text():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(BlockQuoteParagraph, 1, "An unfinished"),
            _paragraph(Paragraph, 2, "running text."),
        )
    )


def _running_text_then_a_blockquote():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "An unfinished"),
            _paragraph(BlockQuoteParagraph, 2, "quote."),
        )
    )


def _two_halves():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(BlockQuoteParagraph, 1, "An unfinished"),
            _paragraph(BlockQuoteParagraph, 2, "quote."),
        )
    )


def _across_a_skipped_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2, 3),
            _paragraph(BlockQuoteParagraph, 1, "An unfinished"),
            _paragraph(BlockQuoteParagraph, 3, "quote."),
        )
    )


def _over_three_pages():
    return _document(
        _chapter(
            "Chapter",
            (1, 2, 3),
            _paragraph(BlockQuoteParagraph, 1, "One"),
            _paragraph(BlockQuoteParagraph, 2, "two"),
            _paragraph(BlockQuoteParagraph, 3, "three."),
        )
    )


def _in_two_sub_chapters():
    first = MesoChapter("First", depth=2, label="Section")
    first.page_layout = _layout(1)
    first.add_sublevel(_paragraph(BlockQuoteParagraph, 1, "An unfinished"))
    second = MesoChapter("Second", depth=2, label="Section")
    second.page_layout = _layout(2)
    second.add_sublevel(_paragraph(BlockQuoteParagraph, 2, "quote."))
    return _document(_chapter("Chapter", (1, 2), first, second))


def _in_a_chapter_and_in_a_sub_chapter():
    sub_chapter = MesoChapter("Sub", depth=2, label="Section")
    sub_chapter.page_layout = _layout(2)
    sub_chapter.add_sublevel(_paragraph(BlockQuoteParagraph, 2, "quote."))
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(BlockQuoteParagraph, 1, "An unfinished"),
            sub_chapter,
        )
    )


def _in_the_same_sub_chapter():
    sub_chapter = MesoChapter("Sub", depth=2, label="Section")
    sub_chapter.page_layout = _layout(1)
    sub_chapter.add_sublevel(_paragraph(BlockQuoteParagraph, 1, "An unfinished"))
    sub_chapter.add_sublevel(_paragraph(BlockQuoteParagraph, 2, "quote."))
    return _document(_chapter("Chapter", (1, 2), sub_chapter))


def _with_empty_blockquotes():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(BlockQuoteParagraph, 1),
            _paragraph(BlockQuoteParagraph, 2, "quote."),
        )
    )


def _two_chapters():
    return _document(
        _chapter("First", (1, 2), _paragraph(BlockQuoteParagraph, 2, "An unfinished")),
        _chapter("Second", (3, 4), _paragraph(BlockQuoteParagraph, 3, "quote.")),
    )


def _line_ends_and_footnote_marks():
    ending = BlockQuoteParagraph(_layout(1))
    ending_sentence = Sentence("Many minds", _layout(1), frozenset({1}))
    ending_sentence.dropped_footnote_marks = ((2, "3"),)
    ending.add_sublevel(ending_sentence)
    starting = BlockQuoteParagraph(_layout(2))
    starting_sentence = Sentence("work as one", _layout(2), frozenset({1, 2}))
    starting_sentence.dropped_footnote_marks = ((1, "4"),)
    starting.add_sublevel(starting_sentence)
    return _document(_chapter("Chapter", (1, 2), ending, starting))


def _anchored(document):
    """A record before and a record after each leaf of the document: the elements
    whose anchor survives the merge, and those that do not."""
    leaves = [
        leaf
        for chapter in document.get_chapters()
        for leaf in leaves_in_reading_order(chapter)
    ]
    return [
        PageRecord.dropped_element(_layout(0), "note", leaf, leaf) for leaf in leaves
    ]


def _where(document, anchor):
    """Where an anchor is in the document, 'gone' when it is no element of it."""
    try:
        return _position(document, anchor)
    except ValueError:
        return "gone"


def _told(document, records):
    return [
        (_where(document, record.before), _where(document, record.after))
        for record in records
    ]


def _warnings(caplog):
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING
    ]


def test_the_flow_given_is_left_as_it_is():
    document = _a_blockquote_cut_by_the_page()
    flow = FlowReader.read(document)
    ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow)
    assert flow == FlowReader.read(document)


def test_a_cut_blockquote_is_one_block_that_keeps_the_id_of_its_first_half():
    flow = FlowReader.read(_a_blockquote_cut_by_the_page())
    merged = ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow).flow
    assert [block.id for block in merged.blocks] == [0, 1, 2, 4]
    assert [sentence.text for sentence in merged.blocks[2].sentences] == [
        "Many minds work.",
        "The conscious mind lets them cooperate.",
        "End.",
    ]


def test_the_line_ends_and_the_footnote_marks_of_the_tail_follow_the_head():
    flow = FlowReader.read(_line_ends_and_footnote_marks())
    merged = ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow).flow
    (sentence,) = merged.blocks[1].sentences
    assert sentence.text == "Many minds work as one"
    assert sentence.line_end_after_words == frozenset({1, 3, 4})
    assert sentence.dropped_footnote_marks == ((2, "3"), (3, "4"))


@pytest.mark.parametrize(
    "make_document, reason",
    [
        (
            _in_two_sub_chapters,
            "they are not siblings: their parents are respectively "
            "Section 'Second' (depth 2) and Section 'First' (depth 2).",
        ),
        (
            _in_a_chapter_and_in_a_sub_chapter,
            "their respective parents are of different types: which are "
            "respectively Section 'Sub' (depth 2) and "
            "Chapter 'Chapter' (depth 1).",
        ),
    ],
)
def test_blockquotes_of_two_holders_are_not_merged_and_the_rule_says_why(
    make_document, reason, caplog
):
    document = make_document()
    flow = FlowReader.read(document)
    merged = ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow).flow
    assert merged.blocks == flow.blocks
    assert [message.endswith(reason) for message in _warnings(caplog)] == [True]


def _a_caption_cut_by_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "Before."),
            _paragraph(CaptionParagraph, 1, "Stage Three: the rabbit, representing"),
            _paragraph(CaptionParagraph, 2, "subtle dullness.", "End."),
            _paragraph(Paragraph, 2, "After."),
        )
    )


def _a_complete_caption():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(CaptionParagraph, 1, "Figure 1. A caption."),
            _paragraph(CaptionParagraph, 2, "Figure 2. Another caption."),
        )
    )


def _a_caption_then_running_text():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(CaptionParagraph, 1, "An unfinished caption"),
            _paragraph(Paragraph, 2, "running text."),
        )
    )


def _a_bullet_item_starts_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(CaptionParagraph, 1, "\u2022 One item"),
            _paragraph(CaptionParagraph, 2, "\u2022 Another item"),
        )
    )


def _a_caption_and_a_blockquote():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(CaptionParagraph, 1, "An unfinished"),
            _paragraph(BlockQuoteParagraph, 2, "quote."),
            _paragraph(CaptionParagraph, 2, "caption."),
        )
    )


def _captions_in_two_sub_chapters():
    first = MesoChapter("First", depth=2, label="Section")
    first.page_layout = _layout(1)
    first.add_sublevel(_paragraph(CaptionParagraph, 1, "An unfinished"))
    second = MesoChapter("Second", depth=2, label="Section")
    second.page_layout = _layout(2)
    second.add_sublevel(_paragraph(CaptionParagraph, 2, "caption."))
    return _document(_chapter("Chapter", (1, 2), first, second))


def test_a_bullet_item_starting_the_page_is_kept_apart_from_the_item_above():
    flow = FlowReader.read(_a_bullet_item_starts_the_page())
    merged = ParagraphMerger(_StructuralInfo()).merge_captions(flow).flow
    assert [sentence.text for sentence in merged.blocks[1].sentences] == [
        "\u2022 One item",
        "\u2022 Another item",
    ]


class _NumberedStructuralInfo(_StructuralInfo):
    valid_rules = _StructuralInfo.valid_rules | {
        NumberedItemStartingAPageIsNotAContinuation.name
    }


def _a_paragraph_cut_by_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "Before.", "It is calm and the mind is"),
            _paragraph(BlockQuoteParagraph, 1, "A complete quote."),
            _paragraph(Paragraph, 2, "clear and deep.", "End."),
            _paragraph(Paragraph, 2, "After."),
        )
    )


def _a_complete_paragraph():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "It is calm."),
            _paragraph(Paragraph, 2, "Another one."),
        )
    )


def _a_box_and_running_text():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(BoxParagraph, 1, "An unfinished"),
            _paragraph(Paragraph, 2, "running text."),
            _paragraph(Paragraph, 2, "More."),
        )
    )


def _a_table_between():
    table = Table(_layout(1), "Table", "Caption", False, [["a", "b"]])
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "The figures align"),
            table,
            _paragraph(Paragraph, 2, "and comment the table."),
        )
    )


def _a_numbered_item_starts_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "1. First item"),
            _paragraph(Paragraph, 1, "2. Second item, not finished"),
            _paragraph(Paragraph, 2, "3. Third item"),
        )
    )


def _no_paragraph_on_the_next_page():
    return _document(
        _chapter("Chapter", (1, 2), _paragraph(Paragraph, 1, "An unfinished"))
    )


def _no_paragraph_on_the_page():
    return _document(
        _chapter("Chapter", (1, 2), _paragraph(Paragraph, 2, "running text."))
    )


def _an_empty_paragraph_ends_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1),
            _paragraph(Paragraph, 2, "running text."),
        )
    )


def _an_empty_paragraph_starts_the_page():
    return _document(
        _chapter(
            "Chapter",
            (1, 2),
            _paragraph(Paragraph, 1, "An unfinished"),
            _paragraph(Paragraph, 2),
        )
    )


def _paragraphs_in_two_sub_chapters():
    first = MesoChapter("First", depth=2, label="Section")
    first.page_layout = _layout(1)
    first.add_sublevel(_paragraph(Paragraph, 1, "An unfinished"))
    second = MesoChapter("Second", depth=2, label="Section")
    second.page_layout = _layout(2)
    second.add_sublevel(_paragraph(Paragraph, 2, "paragraph."))
    return _document(_chapter("Chapter", (1, 2), first, second))


def _paragraphs_in_a_chapter_and_a_sub_chapter():
    sub_chapter = MesoChapter("Sub", depth=2, label="Section")
    sub_chapter.page_layout = _layout(2)
    sub_chapter.add_sublevel(_paragraph(Paragraph, 2, "paragraph."))
    return _document(
        _chapter(
            "Chapter", (1, 2), _paragraph(Paragraph, 1, "An unfinished"), sub_chapter
        )
    )


def _a_sentence_with_line_ends():
    ending = Paragraph(_layout(1))
    ending_sentence = Sentence("Many minds", _layout(1), frozenset({1}))
    ending_sentence.dropped_footnote_marks = ((2, "3"),)
    ending.add_sublevel(ending_sentence)
    starting = Paragraph(_layout(2))
    starting_sentence = Sentence("work as one.", _layout(2), frozenset({1, 2}))
    starting_sentence.dropped_footnote_marks = ((1, "4"),)
    starting.add_sublevel(starting_sentence)
    return _document(_chapter("Chapter", (1, 2), ending, starting))


def _over_three_pages_of_text():
    return _document(
        _chapter(
            "Chapter",
            (1, 2, 3),
            _paragraph(Paragraph, 1, "One"),
            _paragraph(Paragraph, 2, "two"),
            _paragraph(Paragraph, 3, "three."),
        )
    )


def _two_chapters_of_text():
    return _document(
        _chapter("First", (1, 2), _paragraph(Paragraph, 2, "An unfinished")),
        _chapter("Second", (3, 4), _paragraph(Paragraph, 3, "paragraph.")),
    )


def _seen(result):
    return [
        (
            page_break.head.text,
            page_break.head.page_layout,
            page_break.tail.text,
            page_break.tail.page_layout,
            page_break.page_first_line_indentation,
        )
        for page_break in result.page_breaks_seen
    ]


def test_a_cut_paragraph_is_one_block_with_its_sentence_put_together():
    flow = FlowReader.read(_a_paragraph_cut_by_the_page())
    merged = ParagraphMerger(_StructuralInfo()).merge_paragraphs(flow).flow
    assert [block.id for block in merged.blocks] == [0, 1, 2, 4]
    assert [sentence.text for sentence in merged.blocks[1].sentences] == [
        "Before.",
        "It is calm and the mind is clear and deep.",
        "End.",
    ]


def _left(level):
    """What a level holds: the name of a level and what it holds, the class and
    the sentences of a paragraph."""
    left = []
    for sublevel in level.get_sublevels() or []:
        if hasattr(sublevel, "depth"):
            left.append((sublevel.name, _left(sublevel)))
        elif hasattr(sublevel, "get_sentences"):
            left.append(
                (
                    type(sublevel).__name__,
                    [sentence.text for sentence in sublevel.get_sentences() or []],
                )
            )
        else:
            left.append((type(sublevel).__name__,))
    return left


# (the scenario, the structural information it is merged under, what is
# expected: what the document holds, where the anchors of the records (a record
# before and a record after each leaf) stand in it ("gone" for a block that was
# merged into the one before), the warnings, the page breaks that the rules were
# asked about as (head, tail)). They were told by the version of the merges that
# worked on the tree, before it was deleted.
BLOCKQUOTE_SCENARIOS = [
    (
        _a_blockquote_cut_by_the_page,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["Before."]),
                        (
                            "BlockQuoteParagraph",
                            [
                                "Many minds work.",
                                "The conscious mind lets them cooperate.",
                                "End.",
                            ],
                        ),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), ("gone", "gone"), (3, 3)],
            [],
            [],
        ),
    ),
    (
        _a_complete_blockquote,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("BlockQuoteParagraph", ["The mind is calm."]),
                        ("BlockQuoteParagraph", ["Another quote follows."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _a_blockquote_then_running_text,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("BlockQuoteParagraph", ["An unfinished"]),
                        ("Paragraph", ["running text."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _running_text_then_a_blockquote,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["An unfinished"]),
                        ("BlockQuoteParagraph", ["quote."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _two_halves,
        _StructuralInfo({1: {"blockquote_fits_on_page": True}}),
        (
            [
                (
                    "Chapter",
                    [
                        ("BlockQuoteParagraph", ["An unfinished"]),
                        ("BlockQuoteParagraph", ["quote."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _two_halves,
        _StructuralInfo({}, new_chapter_pages=(2,)),
        (
            [
                (
                    "Chapter",
                    [
                        ("BlockQuoteParagraph", ["An unfinished"]),
                        ("BlockQuoteParagraph", ["quote."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _across_a_skipped_page,
        _StructuralInfo({2: {"drop_page": True}}),
        (
            [("Chapter", [("BlockQuoteParagraph", ["An unfinished quote."])])],
            [(1, 1), ("gone", "gone")],
            [],
            [],
        ),
    ),
    (
        _over_three_pages,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("BlockQuoteParagraph", ["One two"]),
                        ("BlockQuoteParagraph", ["three."]),
                    ],
                )
            ],
            [(1, 1), ("gone", "gone"), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _in_two_sub_chapters,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("First", [("BlockQuoteParagraph", ["An unfinished"])]),
                        ("Second", [("BlockQuoteParagraph", ["quote."])]),
                    ],
                )
            ],
            [(2, 2), (4, 4)],
            [
                "The rule MergeNeverCrossesAChapterOrSubChapter forbids merging the paragraph ending page 1 (ends with: 'An unfinished') and the paragraph starting page 2 (starts with: 'quote.'), because they are "
                "not siblings: their parents are respectively Section 'Second' (depth 2) and Section 'First' (depth 2)."
            ],
            [],
        ),
    ),
    (
        _in_a_chapter_and_in_a_sub_chapter,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("BlockQuoteParagraph", ["An unfinished"]),
                        ("Sub", [("BlockQuoteParagraph", ["quote."])]),
                    ],
                )
            ],
            [(1, 1), (3, 3)],
            [
                "The rule MergeNeverCrossesAChapterOrSubChapter forbids merging the paragraph ending page 1 (ends with: 'An unfinished') and the paragraph starting page 2 (starts with: 'quote.'), because their "
                "respective parents are of different types: which are respectively Section 'Sub' (depth 2) and Chapter 'Chapter' (depth 1)."
            ],
            [],
        ),
    ),
    (
        _in_the_same_sub_chapter,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [("Sub", [("BlockQuoteParagraph", ["An unfinished quote."])])],
                )
            ],
            [(2, 2), ("gone", "gone")],
            [],
            [],
        ),
    ),
    (
        _with_empty_blockquotes,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [("BlockQuoteParagraph", []), ("BlockQuoteParagraph", ["quote."])],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _two_chapters,
        _StructuralInfo({}),
        (
            [
                ("First", [("BlockQuoteParagraph", ["An unfinished"])]),
                ("Second", [("BlockQuoteParagraph", ["quote."])]),
            ],
            [(1, 1), (3, 3)],
            [],
            [],
        ),
    ),
    (
        _line_ends_and_footnote_marks,
        _StructuralInfo({}),
        (
            [("Chapter", [("BlockQuoteParagraph", ["Many minds work as one"])])],
            [(1, 1), ("gone", "gone")],
            [],
            [],
        ),
    ),
]

CAPTION_SCENARIOS = [
    (
        _a_caption_cut_by_the_page,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["Before."]),
                        (
                            "CaptionParagraph",
                            [
                                "Stage Three: the rabbit, representing subtle dullness.",
                                "End.",
                            ],
                        ),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), ("gone", "gone"), (3, 3)],
            [],
            [],
        ),
    ),
    (
        _a_complete_caption,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("CaptionParagraph", ["Figure 1. A caption."]),
                        ("CaptionParagraph", ["Figure 2. Another caption."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _a_caption_then_running_text,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("CaptionParagraph", ["An unfinished caption"]),
                        ("Paragraph", ["running text."]),
                    ],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _a_bullet_item_starts_the_page,
        _StructuralInfo({}),
        (
            [("Chapter", [("CaptionParagraph", ["• One item", "• Another item"])])],
            [(1, 1), ("gone", "gone")],
            [],
            [],
        ),
    ),
    (
        _a_caption_and_a_blockquote,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("CaptionParagraph", ["An unfinished"]),
                        ("BlockQuoteParagraph", ["quote."]),
                        ("CaptionParagraph", ["caption."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3)],
            [],
            [],
        ),
    ),
    (
        _captions_in_two_sub_chapters,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("First", [("CaptionParagraph", ["An unfinished"])]),
                        ("Second", [("CaptionParagraph", ["caption."])]),
                    ],
                )
            ],
            [(2, 2), (4, 4)],
            [
                "The rule MergeNeverCrossesAChapterOrSubChapter forbids merging the paragraph ending page 1 (ends with: 'An unfinished') and the paragraph starting page 2 (starts with: 'caption.'), because they "
                "are not siblings: their parents are respectively Section 'Second' (depth 2) and Section 'First' (depth 2)."
            ],
            [],
        ),
    ),
    (
        _a_caption_cut_by_the_page,
        _StructuralInfo({1: {"paragraph_fits_on_page": True}}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["Before."]),
                        ("CaptionParagraph", ["Stage Three: the rabbit, representing"]),
                        ("CaptionParagraph", ["subtle dullness.", "End."]),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3), (4, 4)],
            [],
            [],
        ),
    ),
    (
        _a_caption_cut_by_the_page,
        _StructuralInfo({}, new_chapter_pages=(2,)),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["Before."]),
                        ("CaptionParagraph", ["Stage Three: the rabbit, representing"]),
                        ("CaptionParagraph", ["subtle dullness.", "End."]),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3), (4, 4)],
            [],
            [],
        ),
    ),
]

PARAGRAPH_SCENARIOS = [
    (
        _a_paragraph_cut_by_the_page,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        (
                            "Paragraph",
                            [
                                "Before.",
                                "It is calm and the mind is clear and deep.",
                                "End.",
                            ],
                        ),
                        ("BlockQuoteParagraph", ["A complete quote."]),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), ("gone", "gone"), (3, 3)],
            [],
            [("It is calm and the mind is", "clear and deep.")],
        ),
    ),
    (
        _a_complete_paragraph,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [("Paragraph", ["It is calm."]), ("Paragraph", ["Another one."])],
                )
            ],
            [(1, 1), (2, 2)],
            [],
            [("It is calm.", "Another one.")],
        ),
    ),
    (
        _a_box_and_running_text,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("BoxParagraph", ["An unfinished"]),
                        ("Paragraph", ["running text."]),
                        ("Paragraph", ["More."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3)],
            [],
            [],
        ),
    ),
    (
        _a_table_between,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["The figures align"]),
                        ("Table", []),
                        ("Paragraph", ["and comment the table."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3)],
            [],
            [],
        ),
    ),
    (
        _a_numbered_item_starts_the_page,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["1. First item"]),
                        ("Paragraph", ["2. Second item, not finished 3. Third item"]),
                    ],
                )
            ],
            [(1, 1), (2, 2), ("gone", "gone")],
            [],
            [("2. Second item, not finished", "3. Third item")],
        ),
    ),
    (
        _a_numbered_item_starts_the_page,
        _NumberedStructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["1. First item"]),
                        ("Paragraph", ["2. Second item, not finished"]),
                        ("Paragraph", ["3. Third item"]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3)],
            [],
            [("2. Second item, not finished", "3. Third item")],
        ),
    ),
    (
        _no_paragraph_on_the_next_page,
        _StructuralInfo({}),
        (
            [("Chapter", [("Paragraph", ["An unfinished"])])],
            [(1, 1)],
            [
                "No paragraph with page number 2 found (needed to continue the paragraph of page 1)."
            ],
            [],
        ),
    ),
    (
        _no_paragraph_on_the_page,
        _StructuralInfo({}),
        ([("Chapter", [("Paragraph", ["running text."])])], [(1, 1)], [], []),
    ),
    (
        _an_empty_paragraph_ends_the_page,
        _StructuralInfo({}),
        (
            [("Chapter", [("Paragraph", []), ("Paragraph", ["running text."])])],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _an_empty_paragraph_starts_the_page,
        _StructuralInfo({}),
        (
            [("Chapter", [("Paragraph", ["An unfinished"]), ("Paragraph", [])])],
            [(1, 1), (2, 2)],
            [],
            [],
        ),
    ),
    (
        _paragraphs_in_two_sub_chapters,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("First", [("Paragraph", ["An unfinished"])]),
                        ("Second", [("Paragraph", ["paragraph."])]),
                    ],
                )
            ],
            [(2, 2), (4, 4)],
            [
                "The rule MergeNeverCrossesAChapterOrSubChapter forbids merging the paragraph ending page 1 (ends with: 'An unfinished') and the paragraph starting page 2 (starts with: 'paragraph.'), because they "
                "are not siblings: their parents are respectively Section 'Second' (depth 2) and Section 'First' (depth 2)."
            ],
            [("An unfinished", "paragraph.")],
        ),
    ),
    (
        _paragraphs_in_a_chapter_and_a_sub_chapter,
        _StructuralInfo({}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["An unfinished"]),
                        ("Sub", [("Paragraph", ["paragraph."])]),
                    ],
                )
            ],
            [(1, 1), (3, 3)],
            [
                "The rule MergeNeverCrossesAChapterOrSubChapter forbids merging the paragraph ending page 1 (ends with: 'An unfinished') and the paragraph starting page 2 (starts with: 'paragraph.'), because "
                "their respective parents are of different types: which are respectively Section 'Sub' (depth 2) and Chapter 'Chapter' (depth 1)."
            ],
            [("An unfinished", "paragraph.")],
        ),
    ),
    (
        _a_sentence_with_line_ends,
        _StructuralInfo({}),
        (
            [("Chapter", [("Paragraph", ["Many minds work as one."])])],
            [(1, 1), ("gone", "gone")],
            [],
            [("Many minds", "work as one.")],
        ),
    ),
    (
        _over_three_pages_of_text,
        _StructuralInfo({}),
        (
            [("Chapter", [("Paragraph", ["One two"]), ("Paragraph", ["three."])])],
            [(1, 1), ("gone", "gone"), (2, 2)],
            [],
            [("One", "two")],
        ),
    ),
    (
        _over_three_pages_of_text,
        _StructuralInfo({2: {"drop_page": True}}),
        (
            [("Chapter", [("Paragraph", ["One three."]), ("Paragraph", ["two"])])],
            [(1, 1), (2, 2), ("gone", "gone")],
            [
                "No paragraph with page number 3 found (needed to continue the paragraph of page 2)."
            ],
            [("One", "three.")],
        ),
    ),
    (
        _two_chapters_of_text,
        _StructuralInfo({}),
        (
            [
                ("First", [("Paragraph", ["An unfinished"])]),
                ("Second", [("Paragraph", ["paragraph."])]),
            ],
            [(1, 1), (3, 3)],
            [
                "No paragraph with page number 4 found (needed to continue the paragraph of page 3)."
            ],
            [],
        ),
    ),
    (
        _a_paragraph_cut_by_the_page,
        _StructuralInfo({1: {"paragraph_fits_on_page": True}}),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["Before.", "It is calm and the mind is"]),
                        ("BlockQuoteParagraph", ["A complete quote."]),
                        ("Paragraph", ["clear and deep.", "End."]),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3), (4, 4)],
            [],
            [],
        ),
    ),
    (
        _a_paragraph_cut_by_the_page,
        _StructuralInfo({}, new_chapter_pages=(2,)),
        (
            [
                (
                    "Chapter",
                    [
                        ("Paragraph", ["Before.", "It is calm and the mind is"]),
                        ("BlockQuoteParagraph", ["A complete quote."]),
                        ("Paragraph", ["clear and deep.", "End."]),
                        ("Paragraph", ["After."]),
                    ],
                )
            ],
            [(1, 1), (2, 2), (3, 3), (4, 4)],
            [],
            [],
        ),
    ),
]


def _merged(make_document, structural_info, merge_name):
    document = make_document()
    records = _anchored(document)
    merger = ParagraphMerger(structural_info)
    result = getattr(merger, merge_name)(FlowReader.read(document, records))
    return document, TreeBuilder.fill(document, result.flow), result


def _evidence(result):
    return [
        (page_break.head.text, page_break.tail.text)
        for page_break in result.page_breaks_seen
    ]


@pytest.mark.parametrize(
    "scenarios, merge_name",
    [
        (BLOCKQUOTE_SCENARIOS, "merge_blockquotes"),
        (CAPTION_SCENARIOS, "merge_captions"),
        (PARAGRAPH_SCENARIOS, "merge_paragraphs"),
    ],
    ids=["blockquotes", "captions", "paragraphs"],
)
def test_the_blocks_cut_by_a_page_break_are_merged_as_expected(
    scenarios, merge_name, caplog
):
    for make_document, structural_info, expected in scenarios:
        caplog.clear()
        document, records, result = _merged(make_document, structural_info, merge_name)
        assert (
            _left(document),
            _told(document, records),
            _warnings(caplog),
            _evidence(result),
        ) == expected, make_document.__name__


class _EmptyChapterStructuralInfo(StructuralInfoBase):
    total_page_number = 2
    pages_info = {}


def test_chapter_without_content_is_left_alone_by_the_merger(caplog):
    # The walkers of the merger used to fail on a chapter that holds no
    # sublevel at all ('NoneType' object is not iterable).
    chapter = TopLevelChapter("Chapter")
    for page_number in (1, 2):
        chapter.add_page(
            ExtractedPage(page_number, PageLayout(page_number, page_number), None)
        )
    merger = ParagraphMerger(_EmptyChapterStructuralInfo())
    with caplog.at_level("WARNING", logger="pdf_to_markdown"):
        document = merged(merger, "merge_paragraphs", chapter)
        document = merged(merger, "merge_blockquotes", document.get_chapters()[0])
    assert document.get_chapters()[0].get_sublevels() is None
    assert "No paragraph with page number 2 found" in caplog.text
