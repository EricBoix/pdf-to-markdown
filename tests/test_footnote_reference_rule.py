"""The rule FootnoteReferenceIsSetInASmallerSize: the number that ends a page in
the size of the footnote references of the book is no part of the last sentence
(see ParagraphMerger._without_footnote_reference)."""

import logging

from pdf_to_markdown import (
    ExtractedPage,
    PageFontRegistry,
    PageLayout,
    Paragraph,
    ParagraphMerger,
    Sentence,
    StructuralInfoBase,
    TopLevelChapterOfParagraphs,
)
from pdf_to_markdown.typo_rules import FootnoteReferenceIsSetInASmallerSize

from .fixtures.fixture_structural_info import DeclaresTheMergeRules

BODY_SIZE = 14.4
REFERENCE_SIZE = 10.8


class _StructuralInfo(DeclaresTheMergeRules, StructuralInfoBase):
    pages_info = {}
    total_page_number = 3
    valid_rules = DeclaresTheMergeRules.valid_rules | {
        FootnoteReferenceIsSetInASmallerSize.name
    }
    footnote_reference_sizes = frozenset({11})

    def _holds_new_chapter(self, page_number):
        return False


class _StructuralInfoDeclaringNoSize(_StructuralInfo):
    footnote_reference_sizes = frozenset()


def _page_fonts(
    last_fragment_text, last_fragment_size, text_before="The sentence ends."
):
    page_fonts = PageFontRegistry()
    page_fonts.add(
        1,
        [("Font", text_before), ("Font", last_fragment_text)],
        [BODY_SIZE, last_fragment_size],
    )
    return page_fonts


def _merge(head_text, tail_text, page_fonts, structural_info_class=_StructuralInfo):
    chapter = TopLevelChapterOfParagraphs("Chapter")
    for page_number in (1, 2):
        chapter.add_page(
            ExtractedPage(page_number, PageLayout(page_number + 1, page_number), None)
        )
    for page_number, text in ((1, head_text), (2, tail_text)):
        paragraph = Paragraph(PageLayout(page_number + 1, page_number))
        paragraph.add_sublevel(Sentence(text, PageLayout(page_number + 1, page_number)))
        paragraph.renumber_sublevels()
        chapter.add_sublevel(paragraph)
    chapter.renumber_sublevels()
    ParagraphMerger(
        structural_info_class(), page_fonts
    ).reconstitute_paragraphs_spreading_over_two_pages(chapter)
    return chapter.get_sublevels()


class TestWithoutTheReference:
    rule = FootnoteReferenceIsSetInASmallerSize(frozenset({11}))

    def test_a_number_in_a_declared_size_is_taken_away(self):
        assert (
            self.rule.without_the_reference(
                "It ends.11", [("F", "It ends."), ("F", "11")], [14.4, 10.8]
            )
            == "It ends."
        )

    def test_a_number_in_the_size_of_the_text_stays(self):
        assert (
            self.rule.without_the_reference(
                "It ends.11", [("F", "It ends."), ("F", "11")], [14.4, 14.4]
            )
            == "It ends.11"
        )
        assert (
            self.rule.without_the_reference(
                "It costs 3.5", [("F", "It costs 3.5")], [14.4]
            )
            == "It costs 3.5"
        )

    def test_the_reference_need_not_end_the_page(self):
        fragments = [
            ("F", "It ends."),
            ("F", "2"),
            ("F", " "),
            ("S", "A pull quote."),
        ]
        assert (
            self.rule.without_the_reference(
                "It ends.2", fragments, [14.4, 10.8, 14.4, 14.4]
            )
            == "It ends."
        )

    def test_a_small_number_after_other_text_stays(self):
        assert (
            self.rule.without_the_reference(
                "It ends.2", [("F", "Another text."), ("F", "2")], [14.4, 10.8]
            )
            == "It ends.2"
        )


class TestParagraphsAcrossAPageBreak:
    def test_a_footnote_number_after_the_punctuation_does_not_make_the_head_incomplete(
        self,
    ):
        # Regression: "...colored marks.2" then an indented paragraph starting
        # with an uppercase letter is a new paragraph, not a continuation.
        sublevels = _merge(
            "It is shown with colored marks.2",
            "While this model differs.",
            _page_fonts("2", REFERENCE_SIZE, "It is shown with colored marks."),
        )
        assert len(sublevels) == 2

    def test_the_reference_stays_in_the_text(self):
        sublevels = _merge(
            "It is shown with colored marks.2",
            "While this model differs.",
            _page_fonts("2", REFERENCE_SIZE, "It is shown with colored marks."),
        )
        assert sublevels[0].get_sentences()[0].text.endswith("marks.2")

    def test_a_reference_after_a_comma_leaves_the_head_incomplete(self):
        sublevels = _merge(
            "It lasted seven years,2",
            "While this model differs.",
            _page_fonts("2", REFERENCE_SIZE, "It lasted seven years,"),
        )
        assert len(sublevels) == 1

    def test_a_reference_followed_by_a_pull_quote_is_found(self):
        page_fonts = PageFontRegistry()
        page_fonts.add(
            1,
            [("F", "It ends."), ("F", "2"), ("S", "A pull quote.")],
            [BODY_SIZE, REFERENCE_SIZE, BODY_SIZE],
        )
        sublevels = _merge("It ends.2", "While this goes on.", page_fonts)
        assert len(sublevels) == 2

    def test_a_number_of_the_text_makes_the_head_incomplete(self):
        sublevels = _merge("It lasted for 11", "years.", _page_fonts("11", BODY_SIZE))
        assert len(sublevels) == 1

    def test_without_a_declared_size_the_rule_warns(self, caplog):
        with caplog.at_level(logging.WARNING):
            ParagraphMerger(_StructuralInfoDeclaringNoSize(), PageFontRegistry())
        assert "FootnoteReferenceIsSetInASmallerSize" in caplog.text
