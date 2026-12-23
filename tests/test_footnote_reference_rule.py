"""The rule FootnoteReferenceIsSetInASmallerSize: the number that ends a page in
the size of the footnote references of the book is no part of the last sentence
(see ParagraphMerger._without_footnote_reference)."""

import logging

from pdf_to_markdown import (
    AlignedPage,
    ExtractedPage,
    GeometryBuilder,
    GeometryDeclaration,
    GeometryLine,
    PageGeometry,
    PageGeometryRegistry,
    PageLayout,
    Paragraph,
    ParagraphMerger,
    Sentence,
    Span,
    StructuralInfoBase,
    TopLevelChapter,
)
from pdf_to_markdown.typo_rules import FootnoteReferenceIsSetInASmallerSize

from .fixtures.flow_of import merged
from .fixtures.fixture_structural_info import DeclaresTheMergeRules

BODY_SIZE = 144
REFERENCE_SIZE = 108
# The references of the book are set in a size of their own, in any font
DECLARATION = GeometryDeclaration(
    styles={GeometryDeclaration.FOOTNOTE_REFERENCE: frozenset({(None, 108)})}
)


class _StructuralInfo(DeclaresTheMergeRules, StructuralInfoBase):
    pages_info = {}
    total_page_number = 3
    valid_rules = DeclaresTheMergeRules.valid_rules | {
        FootnoteReferenceIsSetInASmallerSize.name
    }
    geometry = DECLARATION

    def holds_new_chapter(self, page_number):
        return False


class _StructuralInfoDeclaringNoSize(_StructuralInfo):
    geometry = GeometryDeclaration()


def _spans(*pieces):
    """The spans of a page, one per line from the top of the page, from
    (text, size in tenths) pieces, tagged by the geometry layer with the styles
    of the declaration."""
    raw_spans = [
        Span(text, 56, 700 - 14 * place, size)
        for place, (text, size) in enumerate(pieces)
    ]
    return GeometryBuilder(DECLARATION).build(raw_spans).spans


def _page_geometries(spans, page_number=1):
    """A registry whose page holds the (tagged) spans, one per line."""
    page_geometries = PageGeometryRegistry()
    geometry = PageGeometry(
        tuple(GeometryLine(span.baseline_in_points, (span,)) for span in spans)
    )
    page_geometries.add(page_number, geometry, AlignedPage(lines=()))
    return page_geometries


def _page_geometries_ending_with(
    last_fragment_text, last_fragment_size, text_before="The sentence ends."
):
    return _page_geometries(
        _spans((text_before, BODY_SIZE), (last_fragment_text, last_fragment_size))
    )


def _merge(
    head_text, tail_text, page_geometries, structural_info_class=_StructuralInfo
):
    chapter = TopLevelChapter("Chapter")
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
    merger = ParagraphMerger(structural_info_class(), page_geometries=page_geometries)
    return merged(merger, "merge_paragraphs", chapter).get_chapters()[0].get_sublevels()


class TestWithoutTheReference:
    rule = FootnoteReferenceIsSetInASmallerSize()

    def test_a_number_in_a_declared_size_is_taken_away(self):
        assert (
            self.rule.without_the_reference(
                "It ends.11", _spans(("It ends.", 144), ("11", 108))
            )
            == "It ends."
        )

    def test_a_number_in_the_size_of_the_text_stays(self):
        assert (
            self.rule.without_the_reference(
                "It ends.11", _spans(("It ends.", 144), ("11", 144))
            )
            == "It ends.11"
        )
        assert (
            self.rule.without_the_reference(
                "It costs 3.5", _spans(("It costs 3.5", 144))
            )
            == "It costs 3.5"
        )

    def test_the_reference_need_not_end_the_page(self):
        spans = _spans(
            ("It ends.", 144), ("2", 108), (" ", 144), ("A pull quote.", 144)
        )
        assert self.rule.without_the_reference("It ends.2", spans) == "It ends."

    def test_a_small_number_after_other_text_stays(self):
        assert (
            self.rule.without_the_reference(
                "It ends.2", _spans(("Another text.", 144), ("2", 108))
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
            _page_geometries_ending_with(
                "2", REFERENCE_SIZE, "It is shown with colored marks."
            ),
        )
        assert len(sublevels) == 2

    def test_the_reference_stays_in_the_text(self):
        sublevels = _merge(
            "It is shown with colored marks.2",
            "While this model differs.",
            _page_geometries_ending_with(
                "2", REFERENCE_SIZE, "It is shown with colored marks."
            ),
        )
        assert sublevels[0].get_sentences()[0].text.endswith("marks.2")

    def test_a_reference_after_a_comma_leaves_the_head_incomplete(self):
        sublevels = _merge(
            "It lasted seven years,2",
            "While this model differs.",
            _page_geometries_ending_with("2", REFERENCE_SIZE, "It lasted seven years,"),
        )
        assert len(sublevels) == 1

    def test_a_reference_followed_by_a_pull_quote_is_found(self):
        page_geometries = _page_geometries(
            _spans(
                ("It ends.", BODY_SIZE),
                ("2", REFERENCE_SIZE),
                ("A pull quote.", BODY_SIZE),
            )
        )
        sublevels = _merge("It ends.2", "While this goes on.", page_geometries)
        assert len(sublevels) == 2

    def test_a_number_of_the_text_makes_the_head_incomplete(self):
        sublevels = _merge(
            "It lasted for 11", "years.", _page_geometries_ending_with("11", BODY_SIZE)
        )
        assert len(sublevels) == 1

    def test_without_a_declared_size_the_rule_warns(self, caplog):
        with caplog.at_level(logging.WARNING):
            ParagraphMerger(_StructuralInfoDeclaringNoSize())
        assert "FootnoteReferenceIsSetInASmallerSize" in caplog.text
