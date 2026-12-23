"""A BlockBreaker made of the few things that a test of the breaking of a level
chooses (the callbacks that stand for what the levels below do), and the
sequence that holds what it makes."""

from pdf_to_markdown import (
    BlockSequence,
    ExtractedPage,
    HeadingBlock,
    PageLayout,
)
from pdf_to_markdown.BlockBreaker import BlockBreaker, BlockBreakingContext
from pdf_to_markdown.typo_rules import (
    LevelIsOnItsPrintedPage,
    UppercaseNameSplitAcrossLinesIsOneWord,
)


def a_page(page_number, text, reader_page_number=None):
    page = ExtractedPage(
        page_number,
        PageLayout(
            str(page_number) if reader_page_number is None else reader_page_number,
            page_number,
        ),
        None,
    )
    page.set_text(text)
    return page


def a_top_level_chapter(name, *pages):
    """The sequence that holds the heading of a top level chapter made of the
    pages, and the index of that heading."""
    sequence = BlockSequence()
    index = sequence.open_heading(
        name, 1, "Chapter", pages[0].page_layout if pages else None, tuple(pages)
    )
    return sequence, index


def a_breaker(
    sequence,
    level,
    level_splitter,
    sublevel_depth=2,
    sublevel_label="SubChapter",
    break_level=lambda level, contents: None,
    break_paragraphs=lambda level, contents: None,
    level_page_rule=None,
    **options,
):
    return BlockBreaker(
        level,
        level_splitter,
        BlockBreakingContext(
            sequence=sequence,
            block_maker=None,
            break_level_callback=break_level,
            break_paragraphs_callback=break_paragraphs,
            level_page_rule=level_page_rule or LevelIsOnItsPrintedPage(),
            name_rule=UppercaseNameSplitAcrossLinesIsOneWord(),
        ),
        sublevel_depth=sublevel_depth,
        sublevel_label=sublevel_label,
        **options,
    )


def headings(sequence):
    """The headings that the sequence holds, in reading order."""
    return [
        block for block in sequence.to_flow().blocks if isinstance(block, HeadingBlock)
    ]
