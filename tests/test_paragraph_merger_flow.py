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
    FlowReader,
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

from .fixtures.fixture_structural_info import DeclaresTheMergeRules
from .fixtures.outline import _outline, _position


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


# The scenarios, with the structural information they are merged under
SCENARIOS = [
    (_a_blockquote_cut_by_the_page, _StructuralInfo()),
    (_a_complete_blockquote, _StructuralInfo()),
    (_a_blockquote_then_running_text, _StructuralInfo()),
    (_running_text_then_a_blockquote, _StructuralInfo()),
    (_two_halves, _StructuralInfo({1: {"blockquote_fits_on_page": True}})),
    (_two_halves, _StructuralInfo(new_chapter_pages=(2,))),
    (_across_a_skipped_page, _StructuralInfo({2: {"drop_page": True}})),
    (_over_three_pages, _StructuralInfo()),
    (_in_two_sub_chapters, _StructuralInfo()),
    (_in_a_chapter_and_in_a_sub_chapter, _StructuralInfo()),
    (_in_the_same_sub_chapter, _StructuralInfo()),
    (_with_empty_blockquotes, _StructuralInfo()),
    (_two_chapters, _StructuralInfo()),
    (_line_ends_and_footnote_marks, _StructuralInfo()),
]


def _anchored(document):
    """A record before and a record after each leaf of the document: the elements
    whose anchor survives the merge, and those that do not."""
    leaves = [
        leaf
        for chapter in document.get_chapters()
        for leaf in chapter.leaves_in_reading_order()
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


def _on_the_tree(make_document, structural_info, caplog):
    document = make_document()
    records = _anchored(document)
    caplog.clear()
    merger = ParagraphMerger(structural_info)
    for chapter in document.get_chapters():
        merger.reconstitute_blockquotes_spreading_over_two_pages(chapter)
    return document, records, _warnings(caplog)


def _on_the_flow(make_document, structural_info, caplog):
    document = make_document()
    records = _anchored(document)
    caplog.clear()
    flow = ParagraphMerger(structural_info).merge_blockquotes(
        FlowReader.read(document, records)
    )
    return document, TreeBuilder.fill(document, flow), _warnings(caplog)


@pytest.mark.parametrize("make_document, structural_info", SCENARIOS)
def test_the_blockquotes_are_merged_as_on_the_tree(
    make_document, structural_info, caplog
):
    old_document, old_records, old_warnings = _on_the_tree(
        make_document, structural_info, caplog
    )
    new_document, new_records, new_warnings = _on_the_flow(
        make_document, structural_info, caplog
    )
    assert _outline(new_document) == _outline(old_document)
    assert _told(new_document, new_records) == _told(old_document, old_records)
    assert new_warnings == old_warnings


def test_the_flow_given_is_left_as_it_is():
    document = _a_blockquote_cut_by_the_page()
    flow = FlowReader.read(document)
    ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow)
    assert flow == FlowReader.read(document)


def test_a_cut_blockquote_is_one_block_that_keeps_the_id_of_its_first_half():
    flow = FlowReader.read(_a_blockquote_cut_by_the_page())
    merged = ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow)
    assert [block.id for block in merged.blocks] == [0, 1, 2, 4]
    assert [sentence.text for sentence in merged.blocks[2].sentences] == [
        "Many minds work.",
        "The conscious mind lets them cooperate.",
        "End.",
    ]


def test_the_line_ends_and_the_footnote_marks_of_the_tail_follow_the_head():
    flow = FlowReader.read(_line_ends_and_footnote_marks())
    merged = ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow)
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
    merged = ParagraphMerger(_StructuralInfo()).merge_blockquotes(flow)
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


CAPTION_SCENARIOS = [
    (_a_caption_cut_by_the_page, _StructuralInfo()),
    (_a_complete_caption, _StructuralInfo()),
    (_a_caption_then_running_text, _StructuralInfo()),
    (_a_bullet_item_starts_the_page, _StructuralInfo()),
    (_a_caption_and_a_blockquote, _StructuralInfo()),
    (_captions_in_two_sub_chapters, _StructuralInfo()),
    (
        _a_caption_cut_by_the_page,
        _StructuralInfo({1: {"paragraph_fits_on_page": True}}),
    ),
    (_a_caption_cut_by_the_page, _StructuralInfo(new_chapter_pages=(2,))),
]


@pytest.mark.parametrize("make_document, structural_info", CAPTION_SCENARIOS)
def test_the_captions_are_merged_as_on_the_tree(make_document, structural_info, caplog):
    old_document = make_document()
    old_records = _anchored(old_document)
    caplog.clear()
    merger = ParagraphMerger(structural_info)
    for chapter in old_document.get_chapters():
        merger.reconstitute_captions_spreading_over_two_pages(chapter)
    old_warnings = _warnings(caplog)

    new_document = make_document()
    records = _anchored(new_document)
    caplog.clear()
    flow = ParagraphMerger(structural_info).merge_captions(
        FlowReader.read(new_document, records)
    )
    new_records = TreeBuilder.fill(new_document, flow)
    assert _outline(new_document) == _outline(old_document)
    assert _told(new_document, new_records) == _told(old_document, old_records)
    assert _warnings(caplog) == old_warnings


def test_a_bullet_item_starting_the_page_is_kept_apart_from_the_item_above():
    flow = FlowReader.read(_a_bullet_item_starts_the_page())
    merged = ParagraphMerger(_StructuralInfo()).merge_captions(flow)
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


PARAGRAPH_SCENARIOS = [
    (_a_paragraph_cut_by_the_page, _StructuralInfo()),
    (_a_complete_paragraph, _StructuralInfo()),
    (_a_box_and_running_text, _StructuralInfo()),
    (_a_table_between, _StructuralInfo()),
    (_a_numbered_item_starts_the_page, _StructuralInfo()),
    (_a_numbered_item_starts_the_page, _NumberedStructuralInfo()),
    (_no_paragraph_on_the_next_page, _StructuralInfo()),
    (_no_paragraph_on_the_page, _StructuralInfo()),
    (_an_empty_paragraph_ends_the_page, _StructuralInfo()),
    (_an_empty_paragraph_starts_the_page, _StructuralInfo()),
    (_paragraphs_in_two_sub_chapters, _StructuralInfo()),
    (_paragraphs_in_a_chapter_and_a_sub_chapter, _StructuralInfo()),
    (_a_sentence_with_line_ends, _StructuralInfo()),
    (_over_three_pages_of_text, _StructuralInfo()),
    (_over_three_pages_of_text, _StructuralInfo({2: {"drop_page": True}})),
    (_two_chapters_of_text, _StructuralInfo()),
    (
        _a_paragraph_cut_by_the_page,
        _StructuralInfo({1: {"paragraph_fits_on_page": True}}),
    ),
    (_a_paragraph_cut_by_the_page, _StructuralInfo(new_chapter_pages=(2,))),
]


def _seen(merger):
    return [
        (
            page_break.head.text,
            page_break.head.page_layout,
            page_break.tail.text,
            page_break.tail.page_layout,
            page_break.page_first_line_indentation,
        )
        for page_break in merger.page_breaks_seen
    ]


@pytest.mark.parametrize("make_document, structural_info", PARAGRAPH_SCENARIOS)
def test_the_paragraphs_are_merged_as_on_the_tree(
    make_document, structural_info, caplog
):
    old_document = make_document()
    old_records = _anchored(old_document)
    caplog.clear()
    old_merger = ParagraphMerger(structural_info)
    for chapter in old_document.get_chapters():
        old_merger.reconstitute_paragraphs_spreading_over_two_pages(chapter)
    old_warnings = _warnings(caplog)

    new_document = make_document()
    records = _anchored(new_document)
    caplog.clear()
    new_merger = ParagraphMerger(structural_info)
    flow = new_merger.merge_paragraphs(FlowReader.read(new_document, records))
    new_records = TreeBuilder.fill(new_document, flow)
    assert _outline(new_document) == _outline(old_document)
    assert _told(new_document, new_records) == _told(old_document, old_records)
    assert _warnings(caplog) == old_warnings
    assert _seen(new_merger) == _seen(old_merger)


def test_a_cut_paragraph_is_one_block_with_its_sentence_put_together():
    flow = FlowReader.read(_a_paragraph_cut_by_the_page())
    merged = ParagraphMerger(_StructuralInfo()).merge_paragraphs(flow)
    assert [block.id for block in merged.blocks] == [0, 1, 2, 4]
    assert [sentence.text for sentence in merged.blocks[1].sentences] == [
        "Before.",
        "It is calm and the mind is clear and deep.",
        "End.",
    ]
