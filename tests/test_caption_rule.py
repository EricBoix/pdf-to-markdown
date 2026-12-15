"""The captions of the pictures and the boxes: found by their font, an object of
their own. A caption is cut out of the text of its page and never merged; a box is
framed and read like any paragraph."""

from pdf_to_markdown import (
    BoxPlaceholder,
    CaptionPlaceholder,
    FontBlock,
    FontBlockFinder,
    FontBlockMarker,
    GeometryDeclaration,
    PageGeometryRegistry,
    StructuralInfoBase,
)
from pdf_to_markdown.Part import PartKind
from pdf_to_markdown.Splitter import ParagraphAndBlockquoteSplitter
from pdf_to_markdown.typo_rules import (
    BoxIsATitledBlockInACaptionFont,
    CaptionIsSetInACaptionFont,
)

from .fixtures.fixture_geometry import geometry_registry_of

CAPTION_FONT = "CronosPro-LtCapt"
BODY_FONT = "MinionPro-Regular"


class _Finder:
    """A FontBlockFinder fed with fragments that tell their font: those set in one
    of the fonts are in the style of the captions, as the geometry layer tags them."""

    def __init__(self, caption_fonts):
        self._caption_fonts = frozenset(caption_fonts)
        self._finder = FontBlockFinder()

    def _in_the_style(self, fragments):
        return [
            (FontBlockFinder.base_font_name(font_name) in self._caption_fonts, text)
            for font_name, text in fragments
        ]

    def runs(self, fragments):
        return self._finder.runs(self._in_the_style(fragments))

    def find_blocks(self, page_lines, fragments):
        return self._finder.find_blocks(page_lines, self._in_the_style(fragments))


class TestRuns:
    def test_consecutive_fragments_in_the_fonts_make_one_run(self):
        finder = _Finder({CAPTION_FONT, "CronosPro-LtCaptIt"})
        runs = finder.runs(
            [
                ("/AAAABC+" + CAPTION_FONT, "Figure 1. "),
                ("/AAAABD+CronosPro-LtCaptIt", "The monk"),
                ("/AAAAAB+" + BODY_FONT, "Body text"),
                (CAPTION_FONT, "Another"),
            ]
        )
        assert runs == ["figure1themonk", "another"]

    def test_a_short_word_of_another_font_within_the_text_does_not_end_the_run(self):
        finder = _Finder({CAPTION_FONT})
        runs = finder.runs(
            [
                (CAPTION_FONT, "The story, "),
                ("CronosPro-Italic", "I"),
                (CAPTION_FONT, " saw "),
                ("CronosPro-Italic", "it"),
                (CAPTION_FONT, " again."),
                (BODY_FONT, "Body"),
            ]
        )
        assert runs == ["thestoryisawitagain"]

    def test_a_debug_comment_in_the_text_is_no_letter_of_the_page(self):
        assert FontBlockFinder.letters_of("Figure <!-- picture removed --> 50.") == (
            "figure50"
        )

    def test_the_base_name_of_a_font_has_no_slash_and_no_subset_prefix(self):
        assert FontBlockFinder.base_font_name("/AAAABC+A-B") == "A-B"
        assert FontBlockFinder.base_font_name(None) == ""


class TestFindBlocks:
    finder = _Finder({CAPTION_FONT})
    fragments = [
        (BODY_FONT, "Running text goes on for a while. "),
        (CAPTION_FONT, "Attempting to force your attention to remain stable is "),
        (CAPTION_FONT, "like trying to make a sapling grow by stretching it."),
        (BODY_FONT, "More running text follows the picture."),
    ]
    page_lines = [
        "Running text goes on for a while.",
        "",
        "      Attempting to force your attention to remain stable is",
        "      like trying to make a sapling grow by stretching it.",
        "",
        "More running text follows the picture.",
    ]

    def test_the_caption_lines_make_one_block(self):
        blocks, runs_read = self.finder.find_blocks(self.page_lines, self.fragments)
        assert list(blocks) == [2]
        assert blocks[2].lines == tuple(self.page_lines[2:4])
        assert blocks[2].line_above == "Running text goes on for a while."
        assert runs_read == {0}

    def test_a_line_that_mixes_fonts_is_no_block(self):
        blocks, _ = self.finder.find_blocks(
            ["Running text goes on for a while. Attempting to force your attention"],
            self.fragments,
        )
        assert blocks == {}

    def test_a_short_last_line_follows_the_block_it_ends(self):
        blocks, _ = self.finder.find_blocks(
            [
                "Care for the mind like a skilled gardener, and everything",
                "will flower.",
            ],
            [
                (
                    CAPTION_FONT,
                    "Care for the mind like a skilled gardener, and everything "
                    "will flower.",
                )
            ],
        )
        assert len(blocks[0].lines) == 2

    def test_a_text_that_no_line_matches_is_reported(self):
        blocks, runs_read = self.finder.find_blocks(
            ["Nothing of it on this page."], self.fragments
        )
        assert blocks == {}
        assert runs_read == set()

    def test_the_second_line_of_a_title_whose_word_occurs_below_is_no_block(self):
        blocks, _ = self.finder.find_blocks(
            [
                "IMPORTANT REMINDERS ABOUT EXTRAORDINARY",
                "EXPERIENCES",
                "",
                "All these extraordinary experiences develop spontaneously.",
            ],
            [
                (BODY_FONT, "IMPORTANT REMINDERS ABOUT EXTRAORDINARY EXPERIENCES"),
                (
                    CAPTION_FONT,
                    "All these extraordinary experiences develop spontaneously.",
                ),
            ],
        )
        assert list(blocks) == [3]
        assert blocks[3].line_above == "EXPERIENCES"


class TestARunThatTheLinesDoNotReadAsAWholeIsNoBlock:
    def test_the_words_of_a_title_that_begin_a_caption_are_no_caption(self):
        blocks, runs_read = _Finder({CAPTION_FONT}).find_blocks(
            [
                "STAGE ONE",
                "Establishing a Practice",
                "",
                "Stage One: The meditator begins to chase the running elephant.",
            ],
            [
                (CAPTION_FONT, "Stage One: The meditator begins to chase the "),
                (CAPTION_FONT, "running elephant."),
            ],
        )
        assert list(blocks) == [3]
        assert runs_read == {0}


class TestCaptionRule:
    def test_the_lines_of_a_caption_become_one_placeholder(self):
        placeholder = CaptionIsSetInACaptionFont().placeholder_for(
            ["A caption", "on two lines."]
        )
        assert placeholder == "<<caption:A caption\non two lines.>>"
        assert CaptionPlaceholder.PATTERN.fullmatch(placeholder)


class TestBoxRule:
    rule = BoxIsATitledBlockInACaptionFont(maximum_caption_lines=2)

    def test_a_title_in_capitals_above_makes_a_block_a_box(self):
        block = FontBlock(("A line.",), "IMPORTANT REMINDERS ABOUT EXPERIENCES")
        assert "title" in self.rule.why_a_box(block)

    def test_a_long_block_is_a_box(self):
        block = FontBlock(("One.", "Two.", "Three."), "Some text above.")
        assert "3 lines" in self.rule.why_a_box(block)

    def test_a_short_block_under_text_is_no_box(self):
        block = FontBlock(("One.", "Two."), "Some text above.")
        assert self.rule.why_a_box(block) is None

    def test_a_block_starting_the_page_is_no_box_when_short(self):
        assert self.rule.why_a_box(FontBlock(("One.",), "")) is None

    def test_the_box_is_framed_in_the_text(self):
        framed = self.rule.frame(["First line.", "Second line."])
        assert framed == ["<<box>>", "First line.", "Second line.", "<<end box>>"]


class TestSplitterAndPlaceholders:
    splitter = ParagraphAndBlockquoteSplitter(r"\n\n", r"^$(?!)")

    def test_a_caption_placeholder_is_a_caption_part_between_the_paragraphs(self):
        parts = self.splitter.split(
            "First paragraph.\n\n"
            + CaptionPlaceholder.make("A caption\non two lines.")
            + "\n\nSecond paragraph."
        )
        assert [(part.kind, part.text) for part in parts] == [
            (PartKind.PARAGRAPH, "First paragraph."),
            (PartKind.CAPTION, "A caption\non two lines."),
            (PartKind.PARAGRAPH, "Second paragraph."),
        ]

    def test_the_paragraphs_of_a_box_are_box_parts(self):
        parts = self.splitter.split(
            "First paragraph.\n\n"
            + "\n".join(BoxPlaceholder.frame(["Box one.", "", "Box two."]))
            + "\n\nSecond paragraph."
        )
        assert [(part.kind, part.text) for part in parts] == [
            (PartKind.PARAGRAPH, "First paragraph."),
            (PartKind.BOX, "Box one."),
            (PartKind.BOX, "Box two."),
            (PartKind.PARAGRAPH, "Second paragraph."),
        ]


class _Declaring(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1
    valid_rules = frozenset(
        {"CaptionIsSetInACaptionFont", "BoxIsATitledBlockInACaptionFont"}
    )
    geometry = GeometryDeclaration(
        styles={GeometryDeclaration.CAPTION: frozenset({(CAPTION_FONT, None)})}
    )
    caption_maximum_lines = 4


class _DeclaringNoFont(_Declaring):
    geometry = GeometryDeclaration()


class TestDeclaredByTheDocument:
    def test_the_maximum_of_lines_comes_from_the_structural_information(self):
        rule = _Declaring().rule_if_holds("BoxIsATitledBlockInACaptionFont")
        assert rule.maximum_caption_lines == 4

    def test_the_rules_unknown_to_a_document_give_nothing_to_the_code(self):
        class _Silent(_Declaring):
            valid_rules = frozenset()

        assert _Silent().rule_if_holds("CaptionIsSetInACaptionFont") is None
        assert _Silent().rule_if_holds("BoxIsATitledBlockInACaptionFont") is None

    def test_rules_that_hold_without_font_are_reported(self, caplog):
        caplog.set_level("WARNING", logger="pdf_to_markdown")
        FontBlockMarker(_DeclaringNoFont(), PageGeometryRegistry())
        assert "declares no caption style" in caplog.text


class TestFontBlockMarker:
    def _marker(self, valid_rules=None):
        class _Info(_Declaring):
            pass

        if valid_rules is not None:
            _Info.valid_rules = valid_rules
        page_geometries = geometry_registry_of(
            {
                3: [
                    (BODY_FONT, "Running text. "),
                    (CAPTION_FONT, "Care for the mind like a skilled gardener."),
                    (BODY_FONT, "More text."),
                ]
            },
            _Info.geometry,
        )
        return FontBlockMarker(_Info(), page_geometries)

    def test_a_caption_is_replaced_by_its_placeholder(self):
        marked = self._marker().mark(
            "Running text.\n\n   Care for the mind like a skilled gardener.\n\nMore text.",
            3,
        )
        assert marked == (
            "Running text.\n\n<<caption:Care for the mind like a skilled gardener.>>"
            "\n\nMore text."
        )

    def test_a_title_in_capitals_above_makes_the_block_a_box(self):
        marked = self._marker().mark(
            "A TITLE\nCare for the mind like a skilled gardener.", 3
        )
        assert (
            marked
            == "A TITLE\n<<box>>\nCare for the mind like a skilled gardener.\n<<end box>>"
        )

    def test_a_page_without_fonts_is_left_as_it_is(self):
        text = "Care for the mind like a skilled gardener."
        assert self._marker().mark(text, 99) == text

    def test_nothing_is_marked_when_the_rules_do_not_hold(self):
        text = "Care for the mind like a skilled gardener."
        assert self._marker(valid_rules=frozenset()).mark(text, 3) == text

    def test_a_run_that_no_piece_of_text_read_is_reported_once_all_was_split(
        self, caplog
    ):
        caplog.set_level("WARNING", logger="pdf_to_markdown")
        marker = self._marker()
        marker.mark("Nothing of it on this piece of the page.", 3)
        marker.report_runs_never_read()
        assert "page 3 is not found" in caplog.text

    def test_the_name_of_the_level_is_the_title_above_a_block_that_opens_the_text(self):
        marked = self._marker().mark(
            "Care for the mind like a skilled gardener.",
            3,
            title_above="A SUB-CHAPTER NAME",
        )
        assert marked.startswith("<<box>>")


class TestAPullQuoteSetPartlyInACaptionFont:
    def test_a_block_indented_like_the_line_directly_above_is_left_alone(self):
        lines = [
            "    KEY POINT ONE: THE MIND",
            "    The conscious mind does nothing at all.",
        ]
        blocks, _ = _Finder({CAPTION_FONT}).find_blocks(
            lines,
            [
                (BODY_FONT, "KEY POINT ONE: THE MIND"),
                (CAPTION_FONT, "The conscious mind does nothing at all."),
            ],
        )
        assert blocks[1].continues_the_line_above
