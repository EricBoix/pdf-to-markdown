"""The levels broken into blocks (DocumentBlockBreaker, BlockBreaker,
BlockSequence): for each scenario the blocks (ids, depths, kinds, sentences,
layouts, pages) and the warnings are those that the breaking into a tree gave."""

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


def _outline(block):
    """What a block is, as plain values."""
    if isinstance(block, HeadingBlock):
        return (
            "heading",
            block.depth,
            block.label,
            block.name,
            block.page_layout.page_number,
            [page.page_number for page in block.pages],
        )
    if isinstance(block, ParagraphBlock):
        return (
            block.kind.value,
            block.depth,
            block.page_layout.page_number,
            block.is_one_printed_line,
            [
                (sentence.text, sentence.page_layout.page_number)
                for sentence in block.sentences
            ],
        )
    return ("table", block.depth, block.name)


# (the structural information, the chapters, what is expected: the blocks as
# plain values, and the warnings). They were told by the breaking into a tree,
# before it was deleted.
SCENARIOS = [
    (
        _StructuralInfo,
        SUB_CHAPTERS,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1, 2]),
                ("paragraph", 1, 0, True, [("Before any name.", 0)]),
                ("paragraph", 1, 0, False, [("A second paragraph of two lines.", 0)]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Body of alpha.", 0)]),
                ("paragraph", 2, 0, True, [("More of alpha.", 0)]),
                ("paragraph", 2, 1, True, [("Alpha goes on.", 1)]),
                ("paragraph", 2, 1, True, [("A blockquote follows.", 1)]),
                ("blockquote", 2, 1, False, [("Quoted line one quoted line two", 1)]),
                ("heading", 2, "SubChapter", "Beta", 1, []),
                ("paragraph", 2, 1, True, [("Body of beta.", 1)]),
                ("paragraph", 2, 2, True, [("Beta goes on.", 2)]),
            ],
            [
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
            ],
        ),
    ),
    (
        _TwoLevels,
        SUB_CHAPTERS,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1, 2]),
                ("paragraph", 1, 0, True, [("Before any name.", 0)]),
                ("paragraph", 1, 0, False, [("A second paragraph of two lines.", 0)]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Body of alpha.", 0)]),
                ("paragraph", 2, 0, True, [("More of alpha.", 0)]),
                ("paragraph", 2, 1, True, [("Alpha goes on.", 1)]),
                ("paragraph", 2, 1, True, [("A blockquote follows.", 1)]),
                ("blockquote", 2, 1, False, [("Quoted line one quoted line two", 1)]),
                ("heading", 2, "SubChapter", "Beta", 1, []),
                ("paragraph", 2, 1, True, [("Body of beta.", 1)]),
                ("paragraph", 2, 2, True, [("Beta goes on.", 2)]),
            ],
            ["Sublevel name not found.", "Sublevel name not found."],
        ),
    ),
    (
        _OneLevel,
        SUB_CHAPTERS,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1, 2]),
                ("paragraph", 1, 0, True, [("Before any name.", 0)]),
                (
                    "paragraph",
                    1,
                    0,
                    False,
                    [("A second paragraph of two lines.", 0), ("1.", 0), ("Alpha", 0)],
                ),
                ("paragraph", 1, 0, True, [("Body of alpha.", 0)]),
                ("paragraph", 1, 0, True, [("More of alpha.", 0)]),
                ("paragraph", 1, 1, True, [("Alpha goes on.", 1)]),
                ("paragraph", 1, 1, True, [("A blockquote follows.", 1)]),
                ("blockquote", 1, 1, False, [("Quoted line one quoted line two", 1)]),
                ("paragraph", 1, 1, True, [("2.", 1), ("Beta", 1)]),
                ("paragraph", 1, 1, True, [("Body of beta.", 1)]),
                ("paragraph", 1, 2, True, [("Beta goes on.", 2)]),
            ],
            [],
        ),
    ),
    (
        _StructuralInfo,
        SECTIONS,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1, 2]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Alpha opens.", 0)]),
                ("heading", 3, "Section", "Section A", 0, []),
                ("paragraph", 3, 0, True, [("Text of section A.", 0)]),
                ("paragraph", 3, 1, True, [("Section A goes on on the next page.", 1)]),
                ("heading", 3, "Section", "Section B", 1, []),
                ("paragraph", 3, 1, True, [("Text of section B.", 1)]),
                ("heading", 2, "SubChapter", "Beta", 1, []),
                ("paragraph", 2, 1, True, [("Text of beta, in no section.", 1)]),
                ("paragraph", 2, 2, True, [("Beta goes on.", 2)]),
                ("heading", 3, "Section", "Section C", 2, []),
                ("paragraph", 3, 2, True, [("Text of C.", 2)]),
            ],
            [
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
            ],
        ),
    ),
    (
        _StructuralInfo,
        A_SECTION_NAME_ENDING_A_PAGE,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1, 2, 3]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Alpha opens.", 0)]),
                ("heading", 3, "Section", "Section A", 0, []),
                (
                    "paragraph",
                    3,
                    1,
                    True,
                    [("Text of section A, named at the end of the page before.", 1)],
                ),
                ("paragraph", 3, 2, True, [("It goes on.", 2)]),
                ("heading", 3, "Section", "Section B", 2, []),
                ("paragraph", 3, 3, True, [("Text of section B.", 3)]),
            ],
            [
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
            ],
        ),
    ),
    (
        _TwoLevels,
        A_SUB_CHAPTER_NAME_ENDING_A_PAGE,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Alpha opens.", 0)]),
                ("heading", 2, "SubChapter", "Beta", 0, []),
                (
                    "paragraph",
                    2,
                    1,
                    True,
                    [("Text of beta, whose name ended the page before.", 1)],
                ),
            ],
            [],
        ),
    ),
    (
        _StructuralInfo,
        A_SUB_CHAPTER_NAME_ENDING_A_PAGE,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Alpha opens.", 0)]),
                ("heading", 2, "SubChapter", "Beta", 0, []),
                (
                    "paragraph",
                    2,
                    1,
                    True,
                    [("Text of beta, whose name ended the page before.", 1)],
                ),
            ],
            ["Sublevel name not found.", "Sublevel name not found."],
        ),
    ),
    (
        _StructuralInfo,
        A_HIGHER_NAME_AFTER_A_SECTION_NAME_ENDING_A_PAGE,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Alpha opens.", 0)]),
                ("heading", 2, "SubChapter", "Beta", 1, []),
                ("paragraph", 2, 1, True, [("Text of beta.", 1)]),
            ],
            [
                "Sublevel name not found.",
                "The name 'Section A\\n' ends a page but the next page starts with a name of a higher level: it is left out.",
                "Sublevel name not found.",
            ],
        ),
    ),
    (
        _StructuralInfo,
        SEVERAL_CHAPTERS,
        (
            [
                ("heading", 1, "Chapter", "First", 0, [0]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("A.", 0)]),
                ("heading", 3, "Section", "Section A", 0, []),
                ("paragraph", 3, 0, True, [("B.", 0)]),
                ("heading", 1, "Chapter", "Second", 1, [1, 2]),
                ("paragraph", 1, 1, True, [("Text without a name.", 1)]),
                ("heading", 2, "SubChapter", "Gamma", 2, []),
                ("paragraph", 2, 2, True, [("C.", 2)]),
            ],
            [
                "Sublevel name not found.",
                "Sublevel name not found.",
                "Sublevel name not found.",
            ],
        ),
    ),
    (
        _StructuralInfo,
        EMPTY_THINGS,
        (
            [
                ("heading", 1, "Chapter", "Part One", 0, [0, 1]),
                ("heading", 2, "SubChapter", "Alpha", 0, []),
                ("paragraph", 2, 0, True, [("Only text.", 0)]),
            ],
            [
                "Sublevel name not found.",
                "Skipping paragraph with empty text.",
                "Skipping paragraph with empty text.",
                "level with NO text.",
            ],
        ),
    ),
]


@pytest.mark.parametrize("info_class, chapters, expected", SCENARIOS)
def test_the_levels_are_broken_into_the_expected_blocks(
    info_class, chapters, expected, caplog
):
    flow, warnings = _without_a_tree(info_class(), lambda: _chapters(*chapters), caplog)
    assert ([_outline(block) for block in flow.blocks], warnings) == expected
    assert [block.id for block in flow.blocks] == list(range(len(flow.blocks)))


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
