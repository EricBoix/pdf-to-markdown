"""BlockMaker: the one definition of how a part of text, or a table of the
registry, becomes a block of the flow."""

import pytest

from pdf_to_markdown import (
    BlockMaker,
    ConverterError,
    PageLayout,
    ParagraphKind,
    Part,
    PartKind,
    StructuralInfoBase,
)
from pdf_to_markdown.TableRegistry import SpanningCellText, TableContent
from pdf_to_markdown.typo_rules import VerseLineEndsAreKept

LAYOUT = PageLayout(5, 4)


class _StructuralInfo(StructuralInfoBase):
    pages_info = {}
    total_page_number = 1


class _KeepingTheVerse(_StructuralInfo):
    valid_rules = frozenset({VerseLineEndsAreKept.name})


class TestParagraphs:
    def test_a_part_becomes_the_kind_of_paragraph_that_it_is(self):
        maker = BlockMaker(_StructuralInfo())
        kinds = {
            part_kind: maker.paragraph_block(Part(part_kind, "Text."), LAYOUT, 1).kind
            for part_kind in (
                PartKind.PARAGRAPH,
                PartKind.BLOCKQUOTE,
                PartKind.CAPTION,
                PartKind.BOX,
            )
        }
        assert kinds == {
            PartKind.PARAGRAPH: ParagraphKind.PARAGRAPH,
            PartKind.BLOCKQUOTE: ParagraphKind.BLOCKQUOTE,
            PartKind.CAPTION: ParagraphKind.CAPTION,
            PartKind.BOX: ParagraphKind.BOX,
        }

    def test_a_table_is_no_paragraph(self):
        with pytest.raises(ConverterError, match="no paragraph"):
            BlockMaker(_StructuralInfo()).paragraph_block(
                Part(PartKind.TABLE, "TABLE 1"), LAYOUT, 1
            )

    def test_the_block_is_made_of_the_sentences_on_the_layout_of_the_part(self):
        block = BlockMaker(_StructuralInfo()).paragraph_block(
            Part(PartKind.PARAGRAPH, "It is calm. The mind is clear."), LAYOUT, 2
        )
        assert [sentence.text for sentence in block.sentences] == [
            "It is calm.",
            "The mind is clear.",
        ]
        assert {sentence.page_layout for sentence in block.sentences} == {LAYOUT}
        assert (block.id, block.page_layout, block.depth) == (0, LAYOUT, 2)

    @pytest.mark.parametrize(
        "part, expected",
        [
            (Part(PartKind.PARAGRAPH, "One line."), True),
            (Part(PartKind.PARAGRAPH, "One line.\n  \n"), True),
            (Part(PartKind.PARAGRAPH, "A line.\nAnother line."), False),
            (Part(PartKind.BLOCKQUOTE, "One line."), False),
            (Part(PartKind.CAPTION, "One line."), False),
            (Part(PartKind.BOX, "One line."), False),
        ],
    )
    def test_a_paragraph_is_one_printed_line_when_the_text_holds_one_line(
        self, part, expected
    ):
        assert BlockMaker.is_one_printed_line(part) is expected

    def test_the_line_ends_are_kept_for_a_book_that_holds_the_verse_rule(self):
        text = "First line of the verse\nsecond line of the verse."
        kept = BlockMaker(_KeepingTheVerse()).sentences(
            text, LAYOUT, ParagraphKind.PARAGRAPH
        )
        dropped = BlockMaker(_StructuralInfo()).sentences(
            text, LAYOUT, ParagraphKind.PARAGRAPH
        )
        assert kept[0].line_end_after_words
        assert dropped[0].line_end_after_words == frozenset()

    def test_the_line_ends_are_kept_for_the_running_text_only(self):
        sentences = BlockMaker(_KeepingTheVerse()).sentences(
            "First line of the verse\nsecond line of the verse.",
            LAYOUT,
            ParagraphKind.BLOCKQUOTE,
        )
        assert sentences[0].line_end_after_words == frozenset()


class TestTables:
    def _content(self):
        content = TableContent("TABLE 1", "A  caption\n here", True)
        content.rows = [
            ["Head  one", "Head\ntwo"],
            [SpanningCellText("Spans  all"), ""],
        ]
        return content

    def test_the_cells_and_the_caption_are_sanitized(self):
        block = BlockMaker.table_block(self._content(), LAYOUT, 1)
        assert block.rows == (("Head one", "Head two"), ("Spans all", ""))
        assert block.caption == "A caption here"
        assert (block.name, block.has_column_headings) == ("TABLE 1", True)
        assert (block.id, block.page_layout, block.depth) == (0, LAYOUT, 1)

    def test_a_cell_that_spans_stays_one(self):
        block = BlockMaker.table_block(self._content(), LAYOUT, 1)
        assert isinstance(block.rows[1][0], SpanningCellText)
        assert not isinstance(block.rows[0][0], SpanningCellText)

    def test_a_table_without_caption_has_none(self):
        content = self._content()
        content.caption = None
        assert BlockMaker.table_block(content, LAYOUT, 1).caption is None
