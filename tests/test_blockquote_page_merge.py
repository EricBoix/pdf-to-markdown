"""A blockquote (pull quote) cut by a page break is reconstituted by ParagraphMerger."""

from pdf_to_markdown import (
    BlockQuoteParagraph,
    CaptionParagraph,
    ExtractedPage,
    PageLayout,
    Paragraph,
    ParagraphMerger,
    Sentence,
    StructuralInfoBase,
    TopLevelChapter,
)

from .fixtures.fixture_structural_info import DeclaresTheMergeRules
from .fixtures.flow_of import merged


def _paragraph(paragraph_class, page_number, *sentence_texts):
    paragraph = paragraph_class(PageLayout(page_number + 1, page_number))
    for sentence_text in sentence_texts:
        paragraph.add_sublevel(
            Sentence(sentence_text, PageLayout(page_number + 1, page_number))
        )
    paragraph.renumber_sublevels()
    return paragraph


def _described(sublevels):
    """What the paragraphs are: their class and the texts of their sentences (the
    merge builds the tree again, the paragraphs are no longer the same objects)."""
    return [
        (type(paragraph), [sentence.text for sentence in paragraph.get_sentences()])
        for paragraph in sublevels
    ]


class _StructuralInfo(DeclaresTheMergeRules, StructuralInfoBase):
    total_page_number = 3

    def __init__(self, pages_info=None, new_chapter_pages=()):
        super().__init__()
        self._declared_pages_info = pages_info if pages_info is not None else {}
        self._new_chapter_pages = new_chapter_pages

    @property
    def pages_info(self) -> dict:
        return self._declared_pages_info

    def holds_new_chapter(self, page_number):
        return page_number in self._new_chapter_pages


def _merge(structural_info, page_numbers, *paragraphs):
    chapter = TopLevelChapter("Chapter")
    for page_number in page_numbers:
        chapter.add_page(
            ExtractedPage(page_number, PageLayout(page_number + 1, page_number), None)
        )
    for paragraph in paragraphs:
        chapter.add_sublevel(paragraph)
    chapter.renumber_sublevels()
    merger = ParagraphMerger(structural_info)
    return (
        merged(merger, "merge_blockquotes", chapter).get_chapters()[0].get_sublevels()
    )


def test_blockquote_cut_by_a_page_break_is_merged():
    first_half = _paragraph(BlockQuoteParagraph, 1, "Many minds work.", "The conscious")
    second_half = _paragraph(BlockQuoteParagraph, 2, "mind lets them cooperate.")
    remaining = _merge(_StructuralInfo(), (1, 2), first_half, second_half)
    assert _described(remaining) == [
        (
            BlockQuoteParagraph,
            ["Many minds work.", "The conscious mind lets them cooperate."],
        )
    ]


def test_complete_blockquote_is_not_merged_with_the_next_one():
    first = _paragraph(BlockQuoteParagraph, 1, "The mind is calm.")
    second = _paragraph(BlockQuoteParagraph, 2, "Another quote follows.")
    assert _described(_merge(_StructuralInfo(), (1, 2), first, second)) == _described(
        [first, second]
    )


def test_blockquote_is_not_glued_to_a_paragraph_starting_the_next_page():
    quote = _paragraph(BlockQuoteParagraph, 1, "An unfinished")
    paragraph = _paragraph(Paragraph, 2, "running text.")
    assert _described(
        _merge(_StructuralInfo(), (1, 2), quote, paragraph)
    ) == _described([quote, paragraph])


def test_veto_flag_prevents_the_merge():
    first_half = _paragraph(BlockQuoteParagraph, 1, "An unfinished")
    second_half = _paragraph(BlockQuoteParagraph, 2, "quote.")
    structural_info = _StructuralInfo({1: {"blockquote_fits_on_page": True}})
    assert _described(
        _merge(structural_info, (1, 2), first_half, second_half)
    ) == _described([first_half, second_half])


def test_blockquote_is_not_merged_across_a_chapter_start():
    first_half = _paragraph(BlockQuoteParagraph, 1, "An unfinished")
    second_half = _paragraph(BlockQuoteParagraph, 2, "quote.")
    structural_info = _StructuralInfo(new_chapter_pages=(2,))
    assert _described(
        _merge(structural_info, (1, 2), first_half, second_half)
    ) == _described([first_half, second_half])


def test_blockquote_is_merged_across_a_skipped_page():
    first_half = _paragraph(BlockQuoteParagraph, 1, "An unfinished")
    second_half = _paragraph(BlockQuoteParagraph, 3, "quote.")
    structural_info = _StructuralInfo({2: {"drop_page": True}})
    assert _described(_merge(structural_info, (1, 2, 3), first_half, second_half)) == [
        (BlockQuoteParagraph, ["An unfinished quote."])
    ]


def _merge_captions(structural_info, page_numbers, *paragraphs):
    chapter = TopLevelChapter("Chapter")
    for page_number in page_numbers:
        chapter.add_page(
            ExtractedPage(page_number, PageLayout(page_number + 1, page_number), None)
        )
    for paragraph in paragraphs:
        chapter.add_sublevel(paragraph)
    chapter.renumber_sublevels()
    merger = ParagraphMerger(structural_info)
    return merged(merger, "merge_captions", chapter).get_chapters()[0].get_sublevels()


def test_caption_cut_by_a_page_break_is_merged():
    first_half = _paragraph(
        CaptionParagraph, 1, "Stage Three: the rabbit has appeared, representing subtle"
    )
    second_half = _paragraph(CaptionParagraph, 2, "dullness that leads to sleep.")
    (merged_caption,) = _merge_captions(
        _StructuralInfo(), (1, 2), first_half, second_half
    )
    assert merged_caption.get_sentences()[-1].text.endswith(
        "subtle dullness that leads to sleep."
    )


def test_a_caption_is_not_glued_to_the_running_text_starting_the_next_page():
    caption = _paragraph(CaptionParagraph, 1, "An unfinished caption")
    paragraph = _paragraph(Paragraph, 2, "running text.")
    assert _described(
        _merge_captions(_StructuralInfo(), (1, 2), caption, paragraph)
    ) == _described([caption, paragraph])


def test_a_complete_caption_is_not_merged_with_the_next_one():
    first = _paragraph(CaptionParagraph, 1, "Figure 1. A caption.")
    second = _paragraph(CaptionParagraph, 2, "Figure 2. Another caption.")
    assert _described(
        _merge_captions(_StructuralInfo(), (1, 2), first, second)
    ) == _described([first, second])


def test_a_bullet_item_starting_the_next_page_continues_the_caption():
    first_half = _paragraph(CaptionParagraph, 1, "The monkey is black.")
    second_half = _paragraph(CaptionParagraph, 2, "• The flame is small.")
    assert _described(
        _merge_captions(_StructuralInfo(), (1, 2), first_half, second_half)
    ) == [
        (
            CaptionParagraph,
            ["The monkey is black.", "\u2022 The flame is small."],
        )
    ]
