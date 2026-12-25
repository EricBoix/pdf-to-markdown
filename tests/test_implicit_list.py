"""Tests for the lists that the original document sets without the markers of
markdown: their items start with a marker of the book (a dash that a bullet is
folded to, a number followed by a parenthesis) or lie within the span that the
book declares. Once converted to markdown they are tight lists: no blank line
between two items, the page markers standing between two items inside the list.
"""

import pytest
from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    OutputProfile,
    CaptionParagraph,
    ConverterError,
    Document,
    ImplicitListAnnotator,
    ImplicitListDeclaration,
    ImplicitListEnumeratedDeclaration,
    GeometryDeclaration,
    ImplicitListFontBasedDeclaration,
    ImplicitListGluedItemsDeclaration,
    ImplicitListItemArranger,
    ImplicitListMarkerBasedDeclaration,
    ImplicitListPlacement,
    ImplicitListRole,
    ListAnnotationPass,
    MarkdownToDocument,
    MarkdownWriter,
    PagePlacer,
    PageGeometryRegistry,
    PageLayout,
    Paragraph,
    ReferenceDisagreement,
    Sentence,
    TopLevelChapter,
    ConversionSettings,
    Numbering,
    TreeBuilder,
)

from .fixtures.flow_reader import FlowReader
from .fixtures.fixture_geometry import geometry_registry_of

DASH_AND_PARENTHESIS = (r"- ", r"\d+\) ")

PAGE_ONE = PageLayout(1, 0)
PAGE_TWO = PageLayout(2, 1)


def declaration(first_item="First", last_item="Last", start_page=0, end_page=0):
    return ImplicitListDeclaration("list", start_page, first_item, end_page, last_item)


def markers(page_range=None):
    return ImplicitListMarkerBasedDeclaration(
        "markers", DASH_AND_PARENTHESIS, page_range
    )


def lead_words(page_range=None):
    return ImplicitListFontBasedDeclaration("lead words", ("bold",), page_range)


def labels(page_range=None, indented_lines=False):
    return ImplicitListMarkerBasedDeclaration(
        "labels", (r"\([A-Z]\) ",), page_range, indented_lines
    )


def led(text, font="MinionPro-Bold"):
    """The fragments of a text whose first word is set in a font."""
    lead_word, _, rest = text.partition(" ")
    return [
        (f"/ABCDEF+{font}", lead_word),
        ("/ABCDEF+MinionPro-Regular", " " + rest),
    ]


def plain(text):
    """The fragments of a text set in a regular font."""
    return [("/ABCDEF+MinionPro-Regular", text)]


# The styles of the lead words that the declarations of the tests name
LEAD_WORD_STYLES = GeometryDeclaration(
    styles={
        "bold": frozenset({("MinionPro-Bold", None)}),
        "bold_italic": frozenset({("MinionPro-BoldIt", None)}),
        "other_bold": frozenset({("Other-Bold", None)}),
    }
)


def page_geometries_of(pages):
    """The geometry of pages: {page number: [fragments of each text, ...]}."""
    return geometry_registry_of(
        {
            page_number: [fragment for text in texts for fragment in text]
            for page_number, texts in pages.items()
        },
        LEAD_WORD_STYLES,
    )


class TestImplicitListDeclaration:
    def test_a_list_cannot_end_before_it_starts(self):
        with pytest.raises(ConverterError, match="^backwards: .*implicit list"):
            ImplicitListDeclaration("backwards", 5, "First", 4, "Last")

    def test_a_page_range_cannot_end_before_it_starts(self):
        with pytest.raises(ConverterError, match="^backwards: .*implicit list"):
            ImplicitListMarkerBasedDeclaration("backwards", ["- "], (5, 4))
        with pytest.raises(ConverterError, match="^backwards: .*implicit list"):
            ImplicitListFontBasedDeclaration("backwards", ["style"], (5, 4))

    def test_a_font_based_declaration_needs_a_style(self):
        with pytest.raises(ConverterError, match="^no style: .*implicit list"):
            ImplicitListFontBasedDeclaration("no style", [])

    def test_a_marker_based_declaration_needs_valid_markers(self):
        with pytest.raises(ConverterError, match="^no marker: .*implicit list"):
            ImplicitListMarkerBasedDeclaration("no marker", [])
        with pytest.raises(ConverterError, match="^bad marker: .*implicit list"):
            ImplicitListMarkerBasedDeclaration("bad marker", ["("])

    def test_the_page_range_tells_the_pages_that_are_looked_at(self):
        assert markers().covers(999)
        assert markers((3, 5)).covers(3)
        assert markers((3, 5)).covers(5)
        assert not markers((3, 5)).covers(2)
        assert not markers((3, 5)).covers(6)


class TestMarkedItems:
    def test_a_paragraph_starting_with_a_marker_is_an_item(self):
        entries = [("Prose.", 0), ("- one", 0), ("- two", 0), ("More prose.", 0)]
        placements = ImplicitListAnnotator([markers()])
        roles = [placement.role for placement in placements.heuristic_annotate(entries)]
        assert roles == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]

    def test_only_the_items_that_follow_an_item_are_tight(self):
        entries = [("- one", 0), ("- two", 0), ("Prose.", 0), ("- three", 0)]
        placements = ImplicitListAnnotator([markers()]).heuristic_annotate(entries)
        assert [placement.tight for placement in placements] == [
            False,
            True,
            False,
            False,
        ]

    def test_an_item_numbered_with_a_parenthesis_is_an_item(self):
        entries = [("1) get stuck;", 0), ("2) move on;", 0)]
        placements = ImplicitListAnnotator([markers()]).heuristic_annotate(entries)
        assert [placement.content_indentation for placement in placements] == [3, 3]
        assert [placement.added_marker for placement in placements] == ["", ""]

    def test_a_sibling_that_is_not_a_paragraph_ends_the_list(self):
        entries = [("- one", 0), None, ("- two", 0)]
        placements = ImplicitListAnnotator([markers()]).heuristic_annotate(entries)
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
            [declaration("First", "Last", 0, 1), markers()]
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
            [declaration("First", "- Last", 0, 0), markers()]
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
        assert "list: the last item of this implicit list" in caplog.text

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


class TestPageRange:
    def test_a_marker_is_an_item_inside_the_range_only(self):
        annotator = ImplicitListAnnotator([markers((2, 3))])
        placements = annotator.heuristic_annotate(
            [("- before", 1), ("- inside", 2), ("- inside", 3), ("- after", 4)]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]

    def test_a_block_inside_the_range_is_a_list(self):
        annotator = ImplicitListAnnotator(
            [lead_words((2, 3))],
            page_geometries_of({2: [led("Goal: one"), plain("wrapped")]}),
        )
        placements = annotator.heuristic_annotate(
            [("Goal: one", 2, True), ("wrapped", 2, True)]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
        ]

    def test_a_block_outside_the_range_is_no_list(self):
        annotator = ImplicitListAnnotator(
            [lead_words((2, 3))],
            page_geometries_of({5: [led("Goal: one"), plain("wrapped")]}),
        )
        placements = annotator.heuristic_annotate(
            [("Goal: one", 5, True), ("wrapped", 5, True)]
        )
        assert placements == [ImplicitListPlacement()] * 2

    def test_a_block_ends_at_the_end_of_the_range(self):
        annotator = ImplicitListAnnotator(
            [lead_words((2, 3))],
            page_geometries_of(
                {
                    3: [led("Goal: one"), plain("wrapped")],
                    4: [led("Goal: two"), plain("wrapped")],
                }
            ),
        )
        placements = annotator.heuristic_annotate(
            [
                ("Goal: one", 3, True),
                ("wrapped", 3, True),
                ("Goal: two", 4, True),
                ("wrapped", 4, True),
            ]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.NONE,
            ImplicitListRole.NONE,
        ]

    def test_a_lead_word_on_a_page_outside_the_range_starts_no_item(self):
        annotator = ImplicitListAnnotator(
            [lead_words((2, 3))],
            page_geometries_of({2: [led("Goal: one")], 5: [led("Goal: one")]}),
        )
        assert annotator.starts_an_item("Goal: one", 2)
        assert not annotator.starts_an_item("Goal: one", 5)

    def test_a_marker_on_a_page_outside_the_range_starts_no_item(self):
        annotator = ImplicitListAnnotator([markers((2, 3))])
        assert annotator.starts_an_item("- one", 2)
        assert not annotator.starts_an_item("- one", 5)

    def test_two_font_based_declarations_look_for_their_own_styles(self):
        annotator = ImplicitListAnnotator(
            [
                lead_words((2, 2)),
                ImplicitListFontBasedDeclaration("aims", ("other_bold",), (4, 4)),
            ],
            page_geometries_of(
                {
                    2: [led("Goal: one")],
                    4: [
                        led("Goal: not an item"),
                        led("Aim: an item", "Other-Bold"),
                    ],
                }
            ),
        )
        placements = annotator.heuristic_annotate(
            [
                ("Goal: one", 2, True),
                ("Prose.", 3, False),
                ("Goal: not an item", 4, True),
                ("Aim: an item", 4, True),
            ]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
        ]
        assert [
            annotator._lead_word_styles(page_number) for page_number in (2, 3, 4)
        ] == [("bold",), (), ("other_bold",)]


class TestOwnMarker:
    def bold_fonts(self):
        return page_geometries_of(
            {0: [led("1. One: a"), led("10. Ten: b"), led("Goal: c")]}
        )

    def test_an_item_that_bears_a_marker_of_markdown_gets_no_other(self):
        annotator = ImplicitListAnnotator([lead_words()], self.bold_fonts())
        placements = annotator.heuristic_annotate(
            [
                ("1. One: a", 0, True),
                ("10. Ten: b", 0, True),
                ("Goal: c", 0, True),
            ]
        )
        assert [placement.added_marker for placement in placements] == ["", "", "- "]
        assert [placement.content_indentation for placement in placements] == [3, 4, 2]

    def test_numbered_items_are_written_as_an_ordered_list(self):
        text = markdown(
            [
                paragraph("1. One: a", PAGE_ONE),
                paragraph("wrapped", PAGE_ONE),
                paragraph("2. Two: b", PAGE_TWO),
            ],
            declarations=[declaration("1. One", "2. Two", 0, 1)],
        )
        assert "1. One: a wrapped\n   <!-- page reader=2 pdf=2 -->\n2. Two: b" in text


class TestEnumeratedList:
    def enumerated(self, page_range=(0, 1)):
        return ImplicitListEnumeratedDeclaration(
            "stages", ("Alpha", "Beta", "Gamma"), page_range
        )

    def test_the_first_and_the_last_items_are_the_ones_of_the_enumeration(self):
        declaration_of_items = self.enumerated()
        assert declaration_of_items.first_item_start == "Alpha"
        assert declaration_of_items.last_item_start == "Gamma"

    def test_the_beginnings_of_the_items_must_be_different(self):
        with pytest.raises(ConverterError, match="^twice: .*implicit list"):
            ImplicitListEnumeratedDeclaration("twice", ("Alpha", "Alpha"))

    def test_the_items_between_the_first_and_the_last_are_found_in_the_range(self):
        annotator = ImplicitListAnnotator([self.enumerated()])
        placements = annotator.heuristic_annotate(
            [
                ("Alpha item", 0),
                ("Beta item", 0),
                ("Wrapped line", 1),
                ("Gamma item", 1),
                ("Prose.", 1),
            ]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]

    def test_a_list_whose_first_item_is_outside_the_range_is_left_alone(self):
        annotator = ImplicitListAnnotator([self.enumerated((2, 3))])
        placements = annotator.heuristic_annotate(
            [("Alpha item", 0), ("Gamma item", 1)]
        )
        assert placements == [ImplicitListPlacement()] * 2

    def test_a_list_with_no_last_item_is_left_alone_and_reported(self, caplog):
        annotator = ImplicitListAnnotator([self.enumerated()])
        placements = annotator.heuristic_annotate([("Alpha item", 0), ("Beta", 0)])
        assert placements == [ImplicitListPlacement()] * 2
        assert "stages: the last item of this implicit list ('Gamma')" in caplog.text

    def test_an_item_starts_a_page_in_the_range_only(self):
        annotator = ImplicitListAnnotator([self.enumerated((2, 4))])
        assert annotator.starts_an_item("Beta item", 3)
        assert not annotator.starts_an_item("Another line", 3)
        assert not annotator.starts_an_item("Beta item", 5)

    def test_the_last_item_ends_the_list_in_the_range_only(self):
        annotator = ImplicitListAnnotator([self.enumerated((2, 4))])
        assert annotator.ends_a_list("Gamma item", 4)
        assert not annotator.ends_a_list("Beta item", 4)
        assert not annotator.ends_a_list("Gamma item", 5)

    def test_a_declaration_that_enumerates_nothing_cuts_nothing(self):
        assert not self.enumerated().cuts_paragraphs
        assert not declaration().cuts_paragraphs


class TestLeadWordsListWithoutIndentation:
    def bold_italic_fonts(self, *texts):
        return page_geometries_of(
            {
                0: [
                    (
                        led(text, "MinionPro-BoldIt")
                        if text.startswith(("Alpha", "Gamma"))
                        else plain(text)
                    )
                    for text in texts
                ]
            }
        )

    def diagram(self, page_range=None):
        return ImplicitListFontBasedDeclaration(
            "diagram", ("bold_italic",), page_range, indented_lines=False
        )

    def test_the_list_goes_from_the_first_to_the_last_lead_word(self):
        annotator = ImplicitListAnnotator(
            [self.diagram()],
            self.bold_italic_fonts(
                "Prose.", "Alpha one", "wrapped line", "Gamma three", "Prose."
            ),
        )
        placements = annotator.heuristic_annotate(
            [
                ("Prose.", 0),
                ("Alpha one", 0),
                ("wrapped line", 0),
                ("Gamma three", 0),
                ("Prose.", 0),
            ]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]

    def test_a_lead_word_outside_the_range_is_not_looked_at(self):
        annotator = ImplicitListAnnotator(
            [self.diagram((1, 2))], self.bold_italic_fonts("Alpha one", "Gamma")
        )
        placements = annotator.heuristic_annotate([("Alpha one", 0), ("Gamma", 0)])
        assert placements == [ImplicitListPlacement()] * 2

    def test_the_lines_of_the_list_need_not_be_one_printed_line(self):
        annotator = ImplicitListAnnotator(
            [self.diagram()], self.bold_italic_fonts("Alpha one", "Gamma three")
        )
        placements = annotator.heuristic_annotate(
            [("Alpha one", 0, False), ("Gamma three", 0, False)]
        )
        assert [placement.role for placement in placements] == [
            ImplicitListRole.ITEM,
            ImplicitListRole.ITEM,
        ]


class TestLabelledItems:
    """Items that start with a label that is no marker of markdown, e.g. "(A) "."""

    def roles(self, declaration_of_labels, entries):
        annotator = ImplicitListAnnotator([declaration_of_labels])
        return [placement.role for placement in annotator.heuristic_annotate(entries)]

    def test_an_item_that_starts_with_a_label_gets_the_bullet_of_a_list(self):
        annotator = ImplicitListAnnotator([labels()])
        placements = annotator.heuristic_annotate([("(A) first", 0), ("(B) second", 0)])
        assert [placement.added_marker for placement in placements] == ["- ", "- "]
        assert [placement.content_indentation for placement in placements] == [2, 2]

    def test_an_item_that_starts_with_a_marker_of_markdown_gets_no_other(self):
        annotator = ImplicitListAnnotator([markers()])
        placements = annotator.heuristic_annotate(
            [("- one", 0), ("1) two", 0), ("10) ten", 0)]
        )
        assert [placement.added_marker for placement in placements] == ["", "", ""]
        assert [placement.content_indentation for placement in placements] == [2, 3, 4]

    def test_the_lines_that_follow_a_label_are_no_item_by_default(self):
        entries = [("(A) first", 0, True), ("wrapped", 0, True)]
        assert self.roles(labels(), entries) == [
            ImplicitListRole.ITEM,
            ImplicitListRole.NONE,
        ]

    def test_the_one_line_paragraphs_from_a_label_are_a_list(self):
        entries = [
            ("Title:", 0, True),
            ("(A) first", 0, True),
            ("Wrapped one", 0, True),
            ("wrapped two", 0, True),
            ("(B) second", 0, True),
            ("Tail", 0, True),
            ("A paragraph of running text", 0, False),
        ]
        assert self.roles(labels(indented_lines=True), entries) == [
            ImplicitListRole.NONE,
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.ITEM,
            ImplicitListRole.CONTINUATION,
            ImplicitListRole.NONE,
        ]

    def test_a_run_on_a_page_outside_the_range_is_no_list(self):
        entries = [("(A) first", 3, True), ("wrapped", 3, True)]
        assert self.roles(labels((0, 2), indented_lines=True), entries) == [
            ImplicitListRole.NONE,
            ImplicitListRole.NONE,
        ]

    def test_the_lines_of_a_labelled_item_are_merged_into_it(self):
        one_line_paragraphs = [
            paragraph("(A) first line of the item,", PAGE_ONE),
            paragraph("Second line of the item.", PAGE_ONE),
            paragraph("(B) another item", PAGE_ONE),
            paragraph("with a wrapped line.", PAGE_TWO),
        ]
        for one_line_paragraph in one_line_paragraphs:
            one_line_paragraph.is_one_printed_line = True
        text = markdown(
            one_line_paragraphs
            + [paragraph("Running text that is no list.", PAGE_TWO)],
            declarations=[labels(indented_lines=True)],
            page_markers=False,
        )
        assert (
            "- (A) first line of the item, Second line of the item.\n"
            "- (B) another item with a wrapped line.\n\nRunning text" in text
        )


class TestStartsAnItem:
    def test_a_marker_starts_an_item(self):
        annotator = ImplicitListAnnotator([markers()])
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
    return item


def arranged(chapter, declarations, page_geometries=None):
    """The chapter, arranged on the flow of blocks: the chapter that is built
    again from what the arranger returns (the one given is not changed)."""
    document = Document("Test")
    document.add_chapter(chapter)
    flow = ImplicitListItemArranger(
        ImplicitListAnnotator(declarations, page_geometries)
    ).arrange(FlowReader.read(document))
    TreeBuilder.fill(document, flow)
    return document.get_chapters()[0]


def markdown(paragraphs, declarations=(), page_markers=True, maximum_line_length=None):
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PAGE_ONE
    for item in paragraphs:
        chapter.add_sublevel(item)
    # (As the DocumentBuilder does: one paragraph per item, then the page breaks)
    chapter = arranged(chapter, declarations)
    document = Document("Test")
    document.add_chapter(chapter)
    document.page_plan = PagePlacer().place(document)
    ListAnnotationPass(
        ConversionSettings(implicit_list_declarations=list(declarations))
    ).annotate(document)
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(
        md_file,
        maximum_line_length,
        document.page_plan,
    ).write_level(chapter, 2)
    return (OutputProfile.ANNOTATED if page_markers else OutputProfile.CLEAN).strip(
        md_file.file_data_text
    )


class TestMarkdown:
    def test_marked_items_are_written_without_blank_line_between_them(self):
        text = markdown(
            [
                paragraph("Before.", PAGE_ONE),
                paragraph("- one", PAGE_ONE),
                paragraph("- two", PAGE_ONE),
                paragraph("After.", PAGE_ONE),
            ],
            declarations=[markers()],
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
            declarations=[markers()],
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
                ImplicitListEnumeratedDeclaration(
                    "list", ("Skills:", "Mastery:"), (0, 0)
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
                ImplicitListEnumeratedDeclaration("list", ("First", "Last"), (0, 0))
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

    def test_an_indented_block_starting_with_a_lead_word_is_a_list(self):
        page_geometries = page_geometries_of(
            {
                0: [
                    plain("Running text that spans"),
                    led("Goal: Do it, and"),
                    plain("do it well."),
                    led("Mastery: Done."),
                    plain("More running text"),
                    led("Goal: Again."),
                ]
            }
        )
        annotator = ImplicitListAnnotator([lead_words()], page_geometries)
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
        page_geometries = PageGeometryRegistry()
        annotator = ImplicitListAnnotator([lead_words()], page_geometries)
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
            declarations=[markers()],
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


class TestItemArranger:
    def authors_chapter(self):
        glued = Paragraph(PAGE_ONE)
        for text in (
            "Ann Smith is a teacher.",
            "She writes.",
            "Bob Jones is a doctor.",
            "He runs.",
        ):
            glued.add_sublevel(Sentence(text, PAGE_ONE))
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_ONE
        for item in (
            paragraph("Intro.", PAGE_ONE),
            glued,
            paragraph("Cy Brown is a cook.", PAGE_TWO),
            paragraph("Outro.", PAGE_TWO),
        ):
            chapter.add_sublevel(item)
        return chapter

    def declaration(self, item_start_texts, glued=True):
        declaration_class = (
            ImplicitListGluedItemsDeclaration
            if glued
            else ImplicitListEnumeratedDeclaration
        )
        return declaration_class("authors", item_start_texts, (0, 1))

    def split(self, chapter, item_start_texts, glued=True):
        """The chapter arranged with the declaration of the authors."""
        return arranged(chapter, [self.declaration(item_start_texts, glued)])

    @staticmethod
    def texts(chapter):
        return [item.get_markdown_text() for item in chapter.get_sublevels()]

    def test_a_paragraph_holding_two_items_is_cut_before_the_second(self):
        chapter = self.split(
            self.authors_chapter(), ("Ann Smith", "Bob Jones", "Cy Brown")
        )
        assert self.texts(chapter) == [
            "Intro.",
            "Ann Smith is a teacher. She writes.",
            "Bob Jones is a doctor. He runs.",
            "Cy Brown is a cook.",
            "Outro.",
        ]
        Numbering.apply(chapter)
        assert [item.reference.text for item in chapter.get_sublevels()] == [
            ":1",
            ":2",
            ":3",
            ":4",
            ":5",
        ]

    def test_a_declaration_that_does_not_glue_cuts_nothing(self):
        chapter = self.split(
            self.authors_chapter(), ("Ann Smith", "Bob Jones", "Cy Brown"), False
        )
        assert len(self.texts(chapter)) == 4

    def test_a_declaration_of_glued_items_needs_the_beginnings_of_the_items(self):
        with pytest.raises(ConverterError, match="^authors: .*implicit list"):
            self.declaration((), glued=True)

    def test_a_sentence_outside_the_span_is_not_cut(self):
        chapter = self.authors_chapter()
        chapter.get_sublevels()[0].add_sublevel(Sentence("Bob Jones came.", PAGE_ONE))
        chapter = self.split(chapter, ("Ann Smith", "Bob Jones", "Cy Brown"))
        assert self.texts(chapter)[0] == "Intro. Bob Jones came."

    def test_the_cut_items_are_the_items_of_the_list(self):
        chapter = self.authors_chapter()
        texts_before = [item.get_markdown_text() for item in chapter.get_sublevels()]
        assert len(texts_before) == 4
        item_start_texts = ("Ann Smith", "Bob Jones", "Cy Brown")
        chapter = self.split(chapter, item_start_texts)
        document = Document("Test")
        document.add_chapter(chapter)
        document.page_plan = PagePlacer().place(document)
        ListAnnotationPass(
            ConversionSettings(
                implicit_list_declarations=[self.declaration(item_start_texts)]
            )
        ).annotate(document)
        md_file = MdUtils(file_name="unused")
        MarkdownWriter(md_file, page_plan=document.page_plan).write_level(chapter, 2)
        assert (
            "Intro.\n\n- Ann Smith is a teacher. She writes.\n"
            "- Bob Jones is a doctor. He runs.\n- Cy Brown is a cook.\n\nOutro."
        ) in OutputProfile.CLEAN.strip(md_file.file_data_text)

    def test_the_paragraphs_that_continue_an_item_are_merged_into_it(self):
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_ONE
        for item in (
            paragraph("First thing, a lack", PAGE_ONE),
            paragraph("   of motivation.", PAGE_ONE),
            paragraph("Last thing", PAGE_ONE),
        ):
            chapter.add_sublevel(item)
        chapter = arranged(chapter, [declaration("First", "Last", 0, 0)])
        assert [item.get_markdown_text() for item in chapter.get_sublevels()] == [
            "First thing, a lack of motivation.",
            "Last thing",
        ]
        Numbering.apply(chapter)
        assert [item.reference.text for item in chapter.get_sublevels()] == [
            ":1",
            ":2",
        ]

    def test_the_lines_of_a_merged_item_are_broken_as_the_ones_of_a_paragraph(self):
        text = markdown(
            [
                paragraph("First thing, with a long sentence of words.", PAGE_ONE),
                paragraph("   another long sentence of many words.", PAGE_ONE),
                paragraph("Last thing", PAGE_ONE),
            ],
            declarations=[declaration("First", "Last", 0, 0)],
            page_markers=False,
            maximum_line_length=45,
        )
        lines = text.split("\n")
        assert "- First thing, with a long sentence of words." in lines
        assert "another long sentence of many words." in lines
        assert all(len(line) <= 45 for line in lines)

    def test_a_sentence_that_starts_with_a_lead_word_starts_an_item(self):
        page_geometries = page_geometries_of(
            {
                0: [
                    plain("Intro."),
                    led("Alpha one.", "MinionPro-BoldIt"),
                    led("Beta two.", "MinionPro-BoldIt"),
                    plain("wrapped line"),
                    led("Gamma three.", "MinionPro-BoldIt"),
                    plain("Outro."),
                ]
            }
        )
        glued = Paragraph(PAGE_ONE)
        for sentence_text in ("Alpha one.", "Beta two."):
            glued.add_sublevel(Sentence(sentence_text, PAGE_ONE))
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_ONE
        for item in (
            paragraph("Intro.", PAGE_ONE),
            glued,
            paragraph("wrapped line", PAGE_ONE),
            paragraph("Gamma three.", PAGE_ONE),
            paragraph("Outro.", PAGE_ONE),
        ):
            chapter.add_sublevel(item)
        declarations = [
            ImplicitListFontBasedDeclaration(
                "diagram", ("bold_italic",), indented_lines=False
            )
        ]
        chapter = arranged(chapter, declarations, page_geometries)
        assert [item.get_markdown_text() for item in chapter.get_sublevels()] == [
            "Intro.",
            "Alpha one.",
            "Beta two. wrapped line",
            "Gamma three.",
            "Outro.",
        ]

    def test_a_paragraph_holding_three_items_is_cut_twice(self):
        glued = Paragraph(PAGE_ONE)
        for sentence_text in ("Ann one.", "Bob two.", "Cy three.", "More about Cy."):
            glued.add_sublevel(Sentence(sentence_text, PAGE_ONE))
        chapter = TopLevelChapter("Chapter")
        chapter.page_layout = PAGE_ONE
        chapter.add_sublevel(glued)
        chapter.add_sublevel(paragraph("Cy last", PAGE_TWO))
        declarations = [
            ImplicitListGluedItemsDeclaration("trio", ("Ann", "Bob", "Cy"), (0, 1))
        ]
        chapter = arranged(chapter, declarations)
        assert [item.get_markdown_text() for item in chapter.get_sublevels()] == [
            "Ann one.",
            "Bob two.",
            "Cy three. More about Cy.",
            "Cy last",
        ]


class TestMarkerForm:
    """A marker that pandoc does not read as a list ("1) ") is written in the form
    that its declaration gives ("1. "): the markdown then says where the items
    are, whoever reads it."""

    PARENTHESIS_AS_FULL_STOP = (r"(\d+)\) ", r"\1. ")

    def numbered_items(self):
        return ImplicitListMarkerBasedDeclaration(
            "numbered items",
            DASH_AND_PARENTHESIS,
            marker_form=self.PARENTHESIS_AS_FULL_STOP,
        )

    def test_a_marker_that_has_a_form_is_told_to_the_placement(self):
        entries = [("- bullet", 0), ("1) one", 0), ("9) text", 0), ("Prose.", 0)]
        placements = ImplicitListAnnotator([self.numbered_items()]).heuristic_annotate(
            entries
        )
        assert [placement.marker_rewrite for placement in placements] == [
            None,
            self.PARENTHESIS_AS_FULL_STOP,
            self.PARENTHESIS_AS_FULL_STOP,
            None,
        ]

    def test_a_declaration_with_no_form_leaves_the_marker_as_it_is(self):
        placements = ImplicitListAnnotator([markers()]).heuristic_annotate(
            [("1) one", 0)]
        )
        assert placements[0].marker_rewrite is None

    def test_a_form_that_is_no_regular_expression_is_refused(self):
        with pytest.raises(ConverterError, match="form of the marker"):
            ImplicitListMarkerBasedDeclaration("bad", ["1\\) "], marker_form=("(", ""))

    def test_the_items_are_written_with_the_form_of_their_marker(self):
        text = markdown(
            [
                paragraph("Seven factors:", PAGE_ONE),
                paragraph("1) mindfulness", PAGE_ONE),
                paragraph("2) investigation", PAGE_ONE),
                paragraph("- a bullet", PAGE_ONE),
            ],
            declarations=[self.numbered_items()],
            page_markers=False,
        )
        assert "1. mindfulness\n2. investigation\n- a bullet" in text
        assert "1)" not in text

    def test_an_item_of_several_sentences_keeps_them_all(self):
        item = Paragraph(PAGE_ONE)
        for sentence in ("1) It says this.", "It also says that."):
            item.add_sublevel(Sentence(sentence, PAGE_ONE))
        text = markdown(
            [item], declarations=[self.numbered_items()], page_markers=False
        )
        assert "1. It says this. It also says that." in text

    def test_a_paragraph_that_is_no_item_keeps_its_parenthesis(self):
        text = markdown(
            [paragraph("Prose.", PAGE_ONE), paragraph("Then 9) is a text.", PAGE_ONE)],
            declarations=[self.numbered_items()],
            page_markers=False,
        )
        assert "Then 9) is a text." in text

    def test_markdown_written_so_is_read_back_by_the_markdown_alone(self, tmp_path):
        # The markdown tells where the items are: the reader needs nothing but
        # the markdown (and the references that it asserts) to number them
        paragraphs = [paragraph("Seven factors:", PAGE_ONE)] + [
            paragraph(f"{number}) {word}", PAGE_ONE)
            for number, word in enumerate(("mindfulness", "investigation", "energy"), 1)
        ]
        source = tmp_path / "written.md"
        source.write_text(
            "# Test\n\n" + numbered_markdown(paragraphs, self.numbered_items())
        )
        try:
            MarkdownToDocument(str(source)).get_document()
        except ReferenceDisagreement as disagreement:  # pragma: no cover
            pytest.fail(str(disagreement))


def numbered_markdown(paragraphs, declaration):
    """The annotated markdown of paragraphs, numbered as the converter does."""
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = PAGE_ONE
    for item in paragraphs:
        chapter.add_sublevel(item)
    chapter = arranged(chapter, [declaration])
    document = Document("Test")
    document.add_chapter(chapter)
    document.page_plan = PagePlacer().place(document)
    ListAnnotationPass(
        ConversionSettings(implicit_list_declarations=[declaration])
    ).annotate(document)
    Numbering.apply(document)
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(md_file, None, document.page_plan).write_level(chapter, 2)
    return md_file.file_data_text
