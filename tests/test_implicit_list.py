"""Tests for the lists that the original document sets without the markers of
markdown: their items start with a marker of the book (a dash that a bullet is
folded to, a number followed by a parenthesis) or lie within the span that the
book declares. Once converted to markdown they are tight lists: no blank line
between two items, the page markers standing between two items inside the list.
"""

import pytest
from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    CaptionParagraph,
    ConverterError,
    Document,
    ImplicitListAnnotator,
    ImplicitListDeclaration,
    ImplicitListPlacement,
    ImplicitListRole,
    PageBreakInserter,
    PageFontRegistry,
    PageLayout,
    Paragraph,
    Sentence,
    TopLevelChapter,
)

DASH_AND_PARENTHESIS = (r"- ", r"\d+\) ")

PAGE_ONE = PageLayout(1, 0)
PAGE_TWO = PageLayout(2, 1)


def declaration(start_text="First", end_text="Last", start_page=0, end_page=0):
    return ImplicitListDeclaration("list", start_page, start_text, end_page, end_text)


class TestImplicitListDeclaration:
    def test_a_list_cannot_end_before_it_starts(self):
        with pytest.raises(ConverterError):
            ImplicitListDeclaration("backwards", 5, "First", 4, "Last")


class TestMarkedItems:
    def test_a_paragraph_starting_with_a_marker_is_an_item(self):
        entries = [("Prose.", 0), ("- one", 0), ("- two", 0), ("More prose.", 0)]
        placements = ImplicitListAnnotator(marker_patterns=DASH_AND_PARENTHESIS)
        roles = [placement.role for placement in placements.heuristic_annotate(entries)]
        assert roles == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]

    def test_only_the_items_that_follow_an_item_are_tight(self):
        entries = [("- one", 0), ("- two", 0), ("Prose.", 0), ("- three", 0)]
        placements = ImplicitListAnnotator(
            marker_patterns=DASH_AND_PARENTHESIS
        ).heuristic_annotate(entries)
        assert [placement.tight for placement in placements] == [
            False,
            True,
            False,
            False,
        ]

    def test_an_item_numbered_with_a_parenthesis_is_an_item(self):
        entries = [("1) get stuck;", 0), ("2) move on;", 0)]
        placements = ImplicitListAnnotator(
            marker_patterns=DASH_AND_PARENTHESIS
        ).heuristic_annotate(entries)
        assert [placement.content_indentation for placement in placements] == [3, 3]
        assert [placement.added_marker for placement in placements] == ["", ""]

    def test_a_sibling_that_is_not_a_paragraph_ends_the_list(self):
        entries = [("- one", 0), None, ("- two", 0)]
        placements = ImplicitListAnnotator(
            marker_patterns=DASH_AND_PARENTHESIS
        ).heuristic_annotate(entries)
        assert [placement.tight for placement in placements] == [False, False, False]

    def test_without_markers_nor_declarations_nothing_is_an_item(self):
        placements = ImplicitListAnnotator().heuristic_annotate([("- one", 0)])
        assert placements == [ImplicitListPlacement()]


class TestDeclaredList:
    def entries(self):
        return [
            ("Intro.", 0),
            ("First item", 0),
            ("Middle item", 1),
            ("Last item", 1),
            ("Outro.", 1),
        ]

    def test_the_paragraphs_of_the_span_are_items_that_get_a_marker(self):
        annotator = ImplicitListAnnotator(
            [declaration("First", "Last", 0, 1)], DASH_AND_PARENTHESIS
        )
        placements = annotator.heuristic_annotate(self.entries())
        assert [placement.role for placement in placements] == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]
        assert [placement.added_marker for placement in placements] == [
            "",
            "- ",
            "- ",
            "- ",
            "",
        ]
        assert [placement.tight for placement in placements] == [
            False,
            False,
            True,
            True,
            False,
        ]

    def test_an_item_that_bears_a_marker_gets_no_other(self):
        annotator = ImplicitListAnnotator(
            [declaration("First", "- Last", 0, 0)], DASH_AND_PARENTHESIS
        )
        entries = [("First", 0), ("- Last", 0)]
        placements = annotator.heuristic_annotate(entries)
        assert [placement.added_marker for placement in placements] == ["- ", ""]

    def test_a_list_declared_on_another_page_is_left_alone(self):
        annotator = ImplicitListAnnotator([declaration("First", "Last", 7, 7)])
        placements = annotator.heuristic_annotate(self.entries())
        assert placements == [ImplicitListPlacement()] * 5

    def test_a_list_with_no_last_item_is_left_alone_and_reported(self, caplog):
        annotator = ImplicitListAnnotator([declaration("First", "Nothing", 0, 1)])
        placements = annotator.heuristic_annotate(self.entries())
        assert placements == [ImplicitListPlacement()] * 5
        assert "'Nothing'" in caplog.text

    def test_a_list_declared_within_another_is_a_nested_list(self):
        annotator = ImplicitListAnnotator(
            [
                declaration("Outer", "Last", 0, 0),
                declaration("Inner", "Inner end", 0, 0),
            ]
        )
        entries = [
            ("Outer", 0),
            ("Inner", 0),
            ("Inner end", 0),
            ("Last", 0),
        ]
        placements = annotator.heuristic_annotate(entries)
        assert [placement.depth for placement in placements] == [0, 1, 1, 0]
        assert [placement.content_indentation for placement in placements] == [
            2,
            4,
            4,
            2,
        ]
        assert [placement.comment_indentation for placement in placements] == [
            0,
            2,
            4,
            4,
        ]


class TestStartsAnItem:
    def test_a_marker_starts_an_item(self):
        annotator = ImplicitListAnnotator(marker_patterns=DASH_AND_PARENTHESIS)
        assert annotator.starts_an_item("- one", 3)
        assert annotator.starts_an_item("2) two", 3)
        assert not annotator.starts_an_item("Prose.", 3)

    def test_the_first_item_of_a_declared_list_starts_an_item(self):
        annotator = ImplicitListAnnotator([declaration("First", "Last", 2, 4)])
        assert annotator.starts_an_item("First thing", 2)
        assert not annotator.starts_an_item("Other thing", 2)

    def test_a_capital_starting_a_page_of_a_declared_list_starts_an_item(self):
        annotator = ImplicitListAnnotator([declaration("First", "Last", 2, 4)])
        assert annotator.starts_an_item("Another item", 3)
        assert annotator.starts_an_item("Last item", 4)
        assert not annotator.starts_an_item("rest of a cut item", 3)
        assert not annotator.starts_an_item("Another item", 5)


class TestEndsAList:
    def test_the_last_item_of_a_declared_list_ends_the_list(self):
        annotator = ImplicitListAnnotator([declaration("First", "Last", 2, 4)])
        assert annotator.ends_a_list("Last item", 4)
        assert not annotator.ends_a_list("Last item", 3)
        assert not annotator.ends_a_list("Other item", 4)


def paragraph(text, layout):
    item = Paragraph(layout)
    item.add_sublevel(Sentence(text, layout))
    item.renumber_sublevels()
    return item


def markdown(paragraphs, declarations=(), marker_patterns=(), page_markers=True):
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PAGE_ONE
    for item in paragraphs:
        chapter.add_sublevel(item)
    chapter.renumber_sublevels()
    document = Document("Test")
    document.add_chapter(chapter)
    document.maximum_line_length = None
    document.implicit_list_declarations = declarations
    document.list_item_marker_patterns = marker_patterns
    PageBreakInserter().insert_page_breaks(document)
    md_file = MdUtils(file_name="unused")
    chapter.to_markdown(md_file, 2, page_markers=page_markers)
    return md_file.file_data_text


class TestMarkdown:
    def test_marked_items_are_written_without_blank_line_between_them(self):
        text = markdown(
            [
                paragraph("Before.", PAGE_ONE),
                paragraph("- one", PAGE_ONE),
                paragraph("- two", PAGE_ONE),
                paragraph("After.", PAGE_ONE),
            ],
            marker_patterns=DASH_AND_PARENTHESIS,
            page_markers=False,
        )
        assert "\n\nBefore.\n\n- one\n- two\n\nAfter." in text

    def test_a_declared_list_gets_markers(self):
        text = markdown(
            [
                paragraph("Before.", PAGE_ONE),
                paragraph("First thing", PAGE_ONE),
                paragraph("Last thing", PAGE_ONE),
            ],
            declarations=[declaration("First", "Last", 0, 0)],
            page_markers=False,
        )
        assert "\n\nBefore.\n\n- First thing\n- Last thing" in text

    def test_a_page_marker_between_two_items_stays_inside_the_list(self):
        text = markdown(
            [
                paragraph("- one", PAGE_ONE),
                paragraph("- two", PAGE_TWO),
                paragraph("- three", PAGE_TWO),
            ],
            marker_patterns=DASH_AND_PARENTHESIS,
        )
        assert "- one\n  <!-- page reader=2 pdf=2 -->\n- two\n- three" in text

    def test_a_lowercase_paragraph_of_a_declared_list_continues_its_item(self):
        text = markdown(
            [
                paragraph("First thing, a lack", PAGE_ONE),
                paragraph("of motivation.", PAGE_ONE),
                paragraph("Last thing", PAGE_ONE),
            ],
            declarations=[declaration("First", "Last", 0, 0)],
            page_markers=False,
        )
        assert "- First thing, a lack of motivation.\n- Last thing" in text

    def test_a_paragraph_that_starts_no_declared_item_continues_its_item(self):
        text = markdown(
            [
                paragraph("Skills: Learning.", PAGE_ONE),
                paragraph("Purifying the mind.", PAGE_ONE),
                paragraph("Mastery: Done.", PAGE_ONE),
            ],
            declarations=[
                ImplicitListDeclaration(
                    "list", 0, "Skills:", 0, "Mastery:", ("Skills:", "Mastery:")
                )
            ],
            page_markers=False,
        )
        assert "- Skills: Learning. Purifying the mind.\n- Mastery: Done." in text

    def test_the_original_indentation_of_a_continuation_is_dropped(self):
        text = markdown(
            [
                paragraph("First thing, a lack", PAGE_ONE),
                paragraph("   of motivation.", PAGE_ONE),
                paragraph("Last thing", PAGE_ONE),
            ],
            declarations=[declaration("First", "Last", 0, 0)],
            page_markers=False,
        )
        assert "- First thing, a lack of motivation.\n- Last thing" in text

    def test_a_lowercase_paragraph_after_the_last_item_continues_it(self):
        text = markdown(
            [
                paragraph("First thing", PAGE_ONE),
                paragraph("Last thing, you have", PAGE_ONE),
                paragraph("unwavering attention.", PAGE_ONE),
                paragraph("Prose.", PAGE_ONE),
            ],
            declarations=[
                ImplicitListDeclaration(
                    "list", 0, "First", 0, "Last", ("First", "Last")
                )
            ],
            page_markers=False,
        )
        assert "- Last thing, you have unwavering attention.\n\nProse." in text

    def test_a_caption_among_the_items_is_no_item(self):
        chapter_items = [
            paragraph("First thing", PAGE_ONE),
            CaptionParagraph(PAGE_ONE),
            paragraph("Last thing", PAGE_ONE),
        ]
        chapter_items[1].add_sublevel(Sentence("Title of a picture", PAGE_ONE))
        text = markdown(
            chapter_items,
            declarations=[declaration("First", "Last", 0, 0)],
            page_markers=False,
        )
        assert "- First thing\n\nTitle of a picture\n\n- Last thing" in text

    def test_the_lead_words_set_in_a_font_start_the_items(self):
        page_fonts = PageFontRegistry()
        page_fonts.add(
            0,
            [
                ("/ABCDEF+MinionPro-Bold", "Goal:"),
                ("/ABCDEF+MinionPro-Regular", " Do it."),
                ("/ABCDEF+MinionPro-Bold", "Skills:"),
                ("/ABCDEF+MinionPro-Regular", " Learn, then"),
            ],
        )
        annotator = ImplicitListAnnotator(
            [
                ImplicitListDeclaration(
                    "list",
                    0,
                    "Goal:",
                    0,
                    "Skills:",
                    item_start_fonts=("MinionPro-Bold",),
                )
            ],
            page_fonts=page_fonts,
        )
        placements = annotator.heuristic_annotate(
            [("Goal: Do it.", 0), ("Skills: Learn, then", 0), ("Practice.", 0)]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]
        placements = annotator.heuristic_annotate(
            [("Goal: Do it.", 0), ("More about it.", 0), ("Skills: Learn.", 0)]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.ITEM,
        ]

    def test_an_indented_block_starting_with_a_lead_word_is_a_list(self):
        page_fonts = PageFontRegistry()
        page_fonts.add(
            0,
            [
                ("/ABCDEF+MinionPro-Bold", "Goal:"),
                ("/ABCDEF+MinionPro-Bold", "Mastery:"),
            ],
        )
        annotator = ImplicitListAnnotator(
            page_fonts=page_fonts, list_item_fonts=("MinionPro-Bold",)
        )
        placements = annotator.heuristic_annotate(
            [
                ("Running text that spans", 0, False),
                ("Goal: Do it, and", 0, True),
                ("do it well.", 0, True),
                ("Mastery: Done.", 0, True),
                ("More running text", 0, False),
                ("Goal: Again.", 0, True),
            ]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
        ]
        assert [placement.tight for placement in placements] == [
            False,
            False,
            True,
            True,
            False,
            False,
        ]

    def test_a_block_with_no_lead_word_is_no_list(self):
        page_fonts = PageFontRegistry()
        annotator = ImplicitListAnnotator(
            page_fonts=page_fonts, list_item_fonts=("MinionPro-Bold",)
        )
        placements = annotator.heuristic_annotate(
            [("One line.", 0, True), ("Another line.", 0, True)]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.NONE,
            ImplicitListRole.NONE,
        ]

    def test_a_page_marker_before_a_continuation_stays_inside_the_item(self):
        text = markdown(
            [
                paragraph("First thing, a lack", PAGE_ONE),
                paragraph("of motivation.", PAGE_TWO),
                paragraph("Last thing", PAGE_TWO),
            ],
            declarations=[declaration("First", "Last", 0, 1)],
        )
        assert (
            "- First thing, a lack\n  <!-- page reader=2 pdf=2 -->\n  of motivation."
            "\n- Last thing" in text
        )

    def test_a_page_marker_before_the_first_item_is_a_paragraph_of_its_own(self):
        text = markdown(
            [paragraph("Before.", PAGE_ONE), paragraph("- one", PAGE_TWO)],
            marker_patterns=DASH_AND_PARENTHESIS,
        )
        assert "Before.\n\n<!-- page reader=2 pdf=2 -->\n\n- one" in text

    def test_a_nested_list_is_indented(self):
        text = markdown(
            [
                paragraph("Outer", PAGE_ONE),
                paragraph("Inner", PAGE_ONE),
                paragraph("Inner end", PAGE_ONE),
                paragraph("Last", PAGE_ONE),
            ],
            declarations=[
                declaration("Outer", "Last", 0, 0),
                declaration("Inner", "Inner end", 0, 0),
            ],
            page_markers=False,
        )
        assert "- Outer\n  - Inner\n  - Inner end\n- Last" in text

    def test_without_declarations_the_paragraphs_stay_paragraphs(self):
        text = markdown(
            [paragraph("- one", PAGE_ONE), paragraph("- two", PAGE_ONE)],
            page_markers=False,
        )
        assert "- one\n\n- two" in text
