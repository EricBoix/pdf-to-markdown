"""The flow of blocks: a tree read as a flow and built back is the same tree."""

import dataclasses

import pytest
from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    BlockQuoteParagraph,
    BoxParagraph,
    CaptionParagraph,
    Document,
    Flow,
    FlowReader,
    HeadingBlock,
    MarkdownWriter,
    MesoChapter,
    PagePlacer,
    PageLayout,
    PageRecord,
    Paragraph,
    ParagraphBlock,
    ParagraphKind,
    Sentence,
    Table,
    TableBlock,
    TopLevelChapter,
    TreeBuilder,
)

PAGE_ONE = PageLayout(1, 0)
PAGE_TWO = PageLayout(2, 1)
PAGE_THREE = PageLayout(3, 2)


def _paragraph(cls, layout, *texts, line_ends=frozenset()):
    paragraph = cls(layout)
    for text in texts:
        paragraph.add_sublevel(Sentence(text, layout, line_ends))
    paragraph.text = " ".join(texts)
    return paragraph


class _Book:
    """A document with every kind of block and of depth, and what it holds."""

    def __init__(self):
        self.document = Document("A book")
        self.first = TopLevelChapter("First")
        self.first.page_layout = PAGE_ONE
        self.first.pages = ["page one", "page two"]
        self.intro = _paragraph(Paragraph, PAGE_ONE, "Intro.", "More intro.")
        self.part = MesoChapter("Part", depth=2, label="SubChapter")
        self.part.page_layout = PAGE_ONE
        self.section = MesoChapter("Section", depth=3, label="Section")
        self.section.page_layout = PAGE_TWO
        self.deep = _paragraph(Paragraph, PAGE_TWO, "Deep.")
        self.quote = _paragraph(BlockQuoteParagraph, PAGE_TWO, "Quoted.")
        self.box = _paragraph(BoxParagraph, PAGE_TWO, "Boxed.")
        self.caption = _paragraph(CaptionParagraph, PAGE_TWO, "Captioned.")
        self.in_part = _paragraph(Paragraph, PAGE_TWO, "In part.")
        # After the sub-chapter, held by the chapter
        self.after = _paragraph(Paragraph, PAGE_THREE, "After.")
        self.table = Table(
            PAGE_THREE, "Table", "A caption", True, [["a", "b"], ["c", "d"]]
        )
        self.second = TopLevelChapter("Second")
        self.second.page_layout = PAGE_THREE
        self.verse = _paragraph(
            Paragraph, PAGE_THREE, "One two three.", line_ends=frozenset({1})
        )
        self.verse.is_one_printed_line = True
        self.verse.get_sentences()[0].dropped_footnote_marks = ((2, "3"),)
        self.document.add_chapter(self.first)
        self.first.add_sublevel(self.intro)
        self.first.add_sublevel(self.part)
        self.part.add_sublevel(self.in_part)
        self.part.add_sublevel(self.section)
        self.section.add_sublevel(self.deep)
        self.section.add_sublevel(self.quote)
        self.section.add_sublevel(self.box)
        self.section.add_sublevel(self.caption)
        self.first.add_sublevel(self.after)
        self.first.add_sublevel(self.table)
        self.document.add_chapter(self.second)
        self.second.add_sublevel(self.verse)


def _outline(level):
    """What a level holds, as plain values, down to the sentences."""
    outline = []
    for sublevel in level.get_sublevels() or []:
        if isinstance(sublevel, Table):
            outline.append(
                (
                    "Table",
                    sublevel.name,
                    sublevel.caption,
                    sublevel.has_column_headings,
                    sublevel.rows,
                    sublevel.page_layout,
                )
            )
        elif isinstance(sublevel, Paragraph):
            outline.append(
                (
                    type(sublevel).__name__,
                    sublevel.page_layout,
                    sublevel.is_one_printed_line,
                    [
                        (
                            sentence.text,
                            sentence.page_layout,
                            sentence.line_end_after_words,
                            sentence.dropped_footnote_marks,
                        )
                        for sentence in sublevel.get_sentences()
                    ],
                )
            )
        else:
            outline.append(
                (
                    type(sublevel).__name__,
                    sublevel.name,
                    sublevel.depth,
                    sublevel.label,
                    sublevel.page_layout,
                    _outline(sublevel),
                )
            )
    return outline


def _markdown(document, records):
    document.page_plan = PagePlacer().place(document, records)
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(md_file, True, page_plan=document.page_plan).write_sublevels(
        document.get_chapters(), 2, document
    )
    return md_file.file_data_text


class TestReading:
    def test_the_blocks_come_in_reading_order_with_their_depths(self):
        book = _Book()
        flow = FlowReader.read(book.document)
        assert [(type(block).__name__, block.depth) for block in flow.blocks] == [
            ("HeadingBlock", 1),
            ("ParagraphBlock", 1),
            ("HeadingBlock", 2),
            ("ParagraphBlock", 2),
            ("HeadingBlock", 3),
            ("ParagraphBlock", 3),
            ("ParagraphBlock", 3),
            ("ParagraphBlock", 3),
            ("ParagraphBlock", 3),
            ("ParagraphBlock", 1),
            ("TableBlock", 1),
            ("HeadingBlock", 1),
            ("ParagraphBlock", 1),
        ]

    def test_the_ids_are_given_in_reading_order(self):
        flow = FlowReader.read(_Book().document)
        assert [block.id for block in flow.blocks] == list(range(len(flow.blocks)))

    def test_the_kinds_of_the_paragraphs_are_told(self):
        flow = FlowReader.read(_Book().document)
        assert [
            block.kind for block in flow.blocks if isinstance(block, ParagraphBlock)
        ][2:6] == [
            ParagraphKind.PARAGRAPH,
            ParagraphKind.BLOCKQUOTE,
            ParagraphKind.BOX,
            ParagraphKind.CAPTION,
        ]

    def test_a_sentence_keeps_its_line_ends_and_its_footnote_marks(self):
        flow = FlowReader.read(_Book().document)
        sentence = flow.blocks[-1].sentences[0]
        assert sentence.line_end_after_words == frozenset({1})
        assert sentence.dropped_footnote_marks == ((2, "3"),)

    def test_a_top_level_chapter_keeps_its_pages(self):
        flow = FlowReader.read(_Book().document)
        assert flow.blocks[0].pages == ("page one", "page two")

    def test_a_document_is_left_as_it_is(self):
        book = _Book()
        before = _outline(book.document)
        FlowReader.read(book.document)
        assert _outline(book.document) == before


class TestValues:
    def test_the_blocks_and_the_flow_are_immutable(self):
        flow = FlowReader.read(_Book().document)
        with pytest.raises(dataclasses.FrozenInstanceError):
            flow.blocks = ()
        with pytest.raises(dataclasses.FrozenInstanceError):
            flow.blocks[1].kind = ParagraphKind.BOX
        assert isinstance(flow.blocks, tuple)
        assert isinstance(flow.blocks[1].sentences, tuple)
        assert isinstance(flow.blocks[10].rows[0], tuple)


class TestRoundTrip:
    def test_the_tree_built_back_is_the_same_tree(self):
        book = _Book()
        expected = _outline(book.document)
        rebuilt = Document("Rebuilt")
        TreeBuilder.fill(rebuilt, FlowReader.read(book.document))
        assert _outline(rebuilt) == expected

    def test_the_paragraph_after_a_sub_chapter_stays_in_its_chapter(self):
        book = _Book()
        rebuilt = Document("Rebuilt")
        TreeBuilder.fill(rebuilt, FlowReader.read(book.document))
        first = rebuilt.get_chapters()[0]
        assert [type(sublevel).__name__ for sublevel in first.get_sublevels()] == [
            "Paragraph",
            "MesoChapter",
            "Paragraph",
            "Table",
        ]

    def test_filling_replaces_what_the_document_held(self):
        book = _Book()
        flow = FlowReader.read(book.document)
        TreeBuilder.fill(book.document, flow)
        TreeBuilder.fill(book.document, flow)
        assert len(book.document.get_chapters()) == 2

    def test_the_markdown_with_the_page_comments_is_the_same(self):
        book = _Book()
        records = [
            PageRecord.dropped_element(
                PAGE_TWO, "quote dropped", book.after, book.in_part
            ),
            PageRecord.left_out_page(PageLayout(9, 8), "page dropped"),
            PageRecord.page_note(PAGE_ONE, "running header dropped"),
        ]
        expected = _markdown(book.document, records)
        rebuilt = Document("A book")
        rebuilt_records = TreeBuilder.fill(
            rebuilt, FlowReader.read(book.document, records)
        )
        assert _markdown(rebuilt, rebuilt_records) == expected


class TestAnchors:
    def test_a_record_is_anchored_to_the_ids_of_the_blocks(self):
        book = _Book()
        record = PageRecord.dropped_element(PAGE_TWO, "note", book.after, book.intro)
        flow = FlowReader.read(book.document, [record])
        assert flow.page_records[0].before == flow.blocks[9].id
        assert flow.page_records[0].after == flow.blocks[1].id

    def test_the_anchors_are_the_elements_that_were_built(self):
        book = _Book()
        record = PageRecord.dropped_element(PAGE_TWO, "note", book.after, book.intro)
        rebuilt = Document("Rebuilt")
        (built,) = TreeBuilder.fill(rebuilt, FlowReader.read(book.document, [record]))
        first = rebuilt.get_chapters()[0]
        assert built.before is first.get_sublevels()[2]
        assert built.after is first.get_sublevels()[0]

    def test_an_anchor_that_is_not_in_the_document_is_kept_as_it_is(self):
        book = _Book()
        stranger = _paragraph(Paragraph, PAGE_ONE, "Not in the document.")
        record = PageRecord.dropped_element(PAGE_TWO, "note", stranger, None)
        rebuilt = Document("Rebuilt")
        (built,) = TreeBuilder.fill(rebuilt, FlowReader.read(book.document, [record]))
        assert built.before is stranger


class TestEmpty:
    def test_an_empty_document_gives_an_empty_flow_and_back(self):
        flow = FlowReader.read(Document("Empty"))
        assert flow == Flow()
        document = Document("Empty")
        TreeBuilder.fill(document, flow)
        assert document.get_chapters() is None
