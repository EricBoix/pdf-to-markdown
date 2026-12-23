"""The blocks made without a tree (DocumentBlockBreaker, BlockBreaker,
BlockSequence): for each scenario the levels are broken the way they were, into a
tree that FlowReader reads, and into blocks, and the two flows are equal block
for block (ids, depths, kinds, sentences, layouts, pages) with the same
warnings."""

import logging

import pytest

from pdf_to_markdown import (
    BlockSequence,
    ConversionSettings,
    ConverterError,
    Document,
    DocumentBlockBreaker,
    DocumentBuilder,
    ExtractedPage,
    FlowReader,
    HeadingBlock,
    PageGeometryRegistry,
    PageLayout,
    ParagraphAndBlockquoteSplitter,
    ParagraphBlock,
    ParagraphKind,
    SinglePatternSplitter,
    StructuralInfoBase,
    TopLevelChapter,
)

BLOCKQUOTE_PATTERN = r"(?:\A|\n\n)((?: {4}\S(?:(?! {5})[^\n])*(?:\n|\Z))+)(?=\n|\Z)"


class _SubChapterSplitter(SinglePatternSplitter):
    def __init__(self):
        super().__init__(r"\d+\. [A-Za-z ]+\n", r"[A-Za-z ]+")


class _SectionSplitter(SinglePatternSplitter):
    def __init__(self):
        super().__init__(r"Section [A-Z]\n", r"Section [A-Z]")


class _StructuralInfo(StructuralInfoBase):
    pages_info = {}
    total_page_number = 8
    level_names = ("Chapter", "SubChapter", "Section")
    level_splitters = (object, _SubChapterSplitter, _SectionSplitter)

    def lowest_level_to_paragraph_splitter(self):
        return ParagraphAndBlockquoteSplitter(r"\n   ", BLOCKQUOTE_PATTERN)


class _TwoLevels(_StructuralInfo):
    level_names = ("Chapter", "SubChapter")
    level_splitters = (object, _SubChapterSplitter)


class _OneLevel(_StructuralInfo):
    level_names = ("Chapter",)
    level_splitters = (object,)


def _builder(structural_info):
    return DocumentBuilder(
        "unused.pdf",
        Document("Test"),
        structural_info,
        ConversionSettings(page_geometries=PageGeometryRegistry()),
    )


def _chapters(*chapters_pages):
    """The top level chapters, each made of the texts of its pages (the pdf page
    numbers go on from a chapter to the next)."""
    chapters = []
    page_number = 0
    for name, texts in chapters_pages:
        chapter = TopLevelChapter(name)
        for text in texts:
            page = ExtractedPage(
                page_number, PageLayout(str(page_number + 1), page_number), None
            )
            page.set_text(text)
            chapter.add_page(page)
            page_number += 1
        chapter.page_layout = chapter.pages[0].page_layout
        chapters.append(chapter)
    return chapters


def _copies(chapters):
    """Chapters that hold nothing yet, made of the pages of the given ones (the
    breaking of the tree fills a chapter: each way of breaking needs its own, and
    the pages, compared by identity, are shared)."""
    copies = []
    for chapter in chapters:
        copy = TopLevelChapter(chapter.name)
        copy.page_layout = chapter.page_layout
        for page in chapter.pages:
            copy.add_page(page)
        copies.append(copy)
    return copies


def _on_the_tree(structural_info, make_chapters, caplog):
    builder = _builder(structural_info)
    document = builder.document
    for chapter in make_chapters():
        document.add_chapter(chapter)
    caplog.clear()
    for chapter in document.get_chapters():
        builder.break_level(chapter)
    return FlowReader.read(document), _warnings(caplog)


def _without_a_tree(structural_info, make_chapters, caplog):
    builder = _builder(structural_info)
    caplog.clear()
    flow = DocumentBlockBreaker(
        structural_info,
        builder._block_maker,
        builder._table_registry,
        builder._font_block_marker,
    ).break_chapters(make_chapters())
    return flow, _warnings(caplog)


def _warnings(caplog):
    """What was warned about, but for the warnings that name a level by the
    object that held it: the blocks name it by its label, name and depth."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and not any(
            words in record.getMessage()
            for words in (
                "ends the text of",
                "NO text content",
                "does not hold for",
                # (Said by the tree when it makes a sub-chapter before it is named)
                "created with no given name",
            )
        )
    ]


def _paragraphs(*texts):
    return "".join(f"   {text}\n" for text in texts)


SUB_CHAPTERS = [
    (
        "Part One",
        [
            _paragraphs("Before any name.", "A second paragraph\nof two lines.")
            + "1. Alpha\n"
            + _paragraphs("Body of alpha.", "More of alpha."),
            _paragraphs("Alpha goes on.", "A blockquote follows.")
            + "\n    Quoted line one\n    quoted line two\n\n"
            + "2. Beta\n"
            + _paragraphs("Body of beta."),
            _paragraphs("Beta goes on."),
        ],
    )
]

SECTIONS = [
    (
        "Part One",
        [
            "1. Alpha\n"
            + _paragraphs("Alpha opens.")
            + "Section A\n"
            + _paragraphs("Text of section A."),
            _paragraphs("Section A goes on on the next page.")
            + "Section B\n"
            + _paragraphs("Text of section B.")
            + "2. Beta\n"
            + _paragraphs("Text of beta, in no section."),
            _paragraphs("Beta goes on.") + "Section C\n" + _paragraphs("Text of C."),
        ],
    )
]

A_SECTION_NAME_ENDING_A_PAGE = [
    (
        "Part One",
        [
            "1. Alpha\n" + _paragraphs("Alpha opens.") + "Section A\n",
            _paragraphs("Text of section A, named at the end of the page before."),
            _paragraphs("It goes on.") + "Section B\n",
            _paragraphs("Text of section B."),
        ],
    )
]

A_SUB_CHAPTER_NAME_ENDING_A_PAGE = [
    (
        "Part One",
        [
            "1. Alpha\n" + _paragraphs("Alpha opens.") + "2. Beta\n",
            _paragraphs("Text of beta, whose name ended the page before."),
        ],
    )
]

A_HIGHER_NAME_AFTER_A_SECTION_NAME_ENDING_A_PAGE = [
    (
        "Part One",
        [
            "1. Alpha\n" + _paragraphs("Alpha opens.") + "Section A\n",
            "2. Beta\n" + _paragraphs("Text of beta."),
        ],
    )
]

SEVERAL_CHAPTERS = [
    ("First", ["1. Alpha\n" + _paragraphs("A.") + "Section A\n" + _paragraphs("B.")]),
    ("Second", [_paragraphs("Text without a name."), "1. Gamma\n" + _paragraphs("C.")]),
]

EMPTY_THINGS = [
    ("Part One", ["1. Alpha\n" + "   \n   \n" + _paragraphs("Only text."), ""]),
]


SCENARIOS = [
    (_StructuralInfo, SUB_CHAPTERS),
    (_TwoLevels, SUB_CHAPTERS),
    (_OneLevel, SUB_CHAPTERS),
    (_StructuralInfo, SECTIONS),
    (_StructuralInfo, A_SECTION_NAME_ENDING_A_PAGE),
    (_TwoLevels, A_SUB_CHAPTER_NAME_ENDING_A_PAGE),
    (_StructuralInfo, A_SUB_CHAPTER_NAME_ENDING_A_PAGE),
    (_StructuralInfo, A_HIGHER_NAME_AFTER_A_SECTION_NAME_ENDING_A_PAGE),
    (_StructuralInfo, SEVERAL_CHAPTERS),
    (_StructuralInfo, EMPTY_THINGS),
]


@pytest.mark.parametrize("info_class, chapters", SCENARIOS)
def test_the_blocks_are_those_of_the_tree(info_class, chapters, caplog):
    base = _chapters(*chapters)

    def make_chapters():
        return _copies(base)

    on_the_tree, warnings_of_the_tree = _on_the_tree(
        info_class(), make_chapters, caplog
    )
    without_a_tree, warnings_without_a_tree = _without_a_tree(
        info_class(), make_chapters, caplog
    )
    assert without_a_tree.blocks == on_the_tree.blocks
    assert warnings_without_a_tree == warnings_of_the_tree
    assert on_the_tree.blocks, "the scenario holds blocks"


def test_the_scenarios_hold_what_they_are_about():
    """Not vacuous: the deepest scenario has a heading of each depth and
    paragraphs of the kinds that the text holds."""
    flow, _ = _without_a_tree(
        _StructuralInfo(), lambda: _chapters(*SECTIONS), _NoCaplog()
    )
    assert sorted(
        {block.depth for block in flow.blocks if isinstance(block, HeadingBlock)}
    ) == [1, 2, 3]
    assert [block.name for block in flow.blocks if isinstance(block, HeadingBlock)] == [
        "Part One",
        "Alpha",
        "Section A",
        "Section B",
        "Beta",
        "Section C",
    ]
    assert [block.id for block in flow.blocks] == list(range(len(flow.blocks)))


def test_a_blockquote_is_a_block_of_its_own_kind():
    flow, _ = _without_a_tree(
        _TwoLevels(), lambda: _chapters(*SUB_CHAPTERS), _NoCaplog()
    )
    assert ParagraphKind.BLOCKQUOTE in {
        block.kind for block in flow.blocks if isinstance(block, ParagraphBlock)
    }


class _NoCaplog:
    """What a test that does not look at the warnings gives instead of caplog."""

    records = ()

    def clear(self):
        pass


class TestTheNameThatEndsTheLastPage:
    def test_it_is_left_out_with_a_warning_that_names_the_level(self, caplog):
        chapters = [
            ("Part One", ["1. Alpha\n" + _paragraphs("Alpha opens.") + "Section A\n"])
        ]
        with caplog.at_level(logging.WARNING, logger="pdf_to_markdown"):
            flow, _ = _without_a_tree(
                _StructuralInfo(), lambda: _chapters(*chapters), caplog
            )
        messages = [record.getMessage() for record in caplog.records]
        assert any(
            "The name 'Section A\\n' ends the text of Chapter 'Part One' (depth 1)"
            in message
            for message in messages
        )
        assert [
            block.name for block in flow.blocks if isinstance(block, HeadingBlock)
        ] == [
            "Part One",
            "Alpha",
        ]


class TestBlockSequence:
    def _sequence(self):
        sequence = BlockSequence()
        chapter = sequence.open_heading("Part", 1, "Chapter", None)
        return sequence, chapter

    def test_a_heading_of_a_depth_with_no_open_level_above_is_refused(self):
        with pytest.raises(ConverterError, match="no open level of depth 1"):
            BlockSequence().open_heading("Alpha", 2, "SubChapter", None)

    def test_a_block_can_only_be_added_to_a_level_that_is_open(self):
        sequence, chapter = self._sequence()
        first = sequence.open_heading("Alpha", 2, "SubChapter", None)
        sequence.open_heading("Beta", 2, "SubChapter", None)
        paragraph = ParagraphBlock(0, ParagraphKind.PARAGRAPH, (), None, 2)
        with pytest.raises(ConverterError, match="no longer open"):
            sequence.add_leaf(first, paragraph)
        sequence.add_leaf(chapter, paragraph) if False else None

    def test_the_last_thing_that_a_level_holds_is_told(self):
        sequence, chapter = self._sequence()
        assert sequence.last_heading_held_by(chapter) is None
        alpha = sequence.open_heading("Alpha", 2, "SubChapter", None)
        assert sequence.last_heading_held_by(chapter) == alpha
        sequence.add_leaf(
            alpha, ParagraphBlock(0, ParagraphKind.PARAGRAPH, (), None, 2)
        )
        assert sequence.last_heading_held_by(alpha) is None
        beta = sequence.open_heading("Beta", 2, "SubChapter", None)
        assert sequence.last_heading_held_by(chapter) == beta

    def test_the_ids_are_given_in_reading_order(self):
        sequence, chapter = self._sequence()
        sequence.open_heading("Alpha", 2, "SubChapter", None)
        sequence.open_heading("Beta", 2, "SubChapter", None)
        assert [block.id for block in sequence.to_flow().blocks] == [0, 1, 2]

    def test_the_page_of_a_level_can_be_put_after_its_text(self):
        sequence, chapter = self._sequence()
        alpha = sequence.open_heading("Alpha", 2, "SubChapter", PageLayout(2, 1))
        sequence.set_layout(alpha, PageLayout(1, 0))
        assert sequence.heading(alpha).page_layout == PageLayout(1, 0)
