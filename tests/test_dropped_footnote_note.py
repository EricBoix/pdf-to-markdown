"""A footnote mark that the rule FootnoteMarkIsDropped dropped leaves a note in
the markdown written with the debug comments, where it stood."""

from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    OutputProfile,
    Document,
    DroppedFootnoteMark,
    DroppedFootnoteMarkPlacer,
    GeometryBuilder,
    GeometryDeclaration,
    LineAligner,
    MarkdownWriter,
    PageLayout,
    Paragraph,
    Sentence,
    Span,
    TopLevelChapter,
    TreeBuilder,
)

from .fixtures.flow_reader import FlowReader
from pdf_to_markdown.typo_rules import FootnoteMarkIsDropped

BODY_SIZE = 100
MARK_SIZE = 58

DECLARATION = GeometryDeclaration(
    baseline_tolerance=3,
    raised_mark_sizes_in_tenths=frozenset({MARK_SIZE}),
    raised_mark_maximum_offset=4,
)


def _dropped_marks(page_text, spans, page_number=0):
    geometry = GeometryBuilder(DECLARATION).build(spans)
    aligned_page = LineAligner().align(page_text, geometry, page_number)
    return FootnoteMarkIsDropped().dropped_marks(page_number, page_text, aligned_page)


def _document(*sentence_texts_by_paragraph):
    layout = PageLayout(1, 0)
    chapter = TopLevelChapter("Chapter")
    chapter.page_layout = layout
    for sentence_texts in sentence_texts_by_paragraph:
        paragraph = Paragraph(layout)
        for text in sentence_texts:
            paragraph.add_sublevel(Sentence(text, layout))
        chapter.add_sublevel(paragraph)
    document = Document("Test")
    document.add_chapter(chapter)
    return document


def _place(document, marks):
    """The marks placed in the sentences of the document, as built again from the
    flow."""
    TreeBuilder.fill(
        document, DroppedFootnoteMarkPlacer().place(FlowReader.read(document), marks)
    )


def _markdown(document, page_markers):
    md_file = MdUtils(file_name="unused")
    MarkdownWriter(md_file).write_sublevels(document.get_chapters(), 2, document)
    return (
        (OutputProfile.ANNOTATED if page_markers else OutputProfile.CLEAN).strip(
            md_file.file_data_text
        )
    ).strip("\n")


class TestTheRuleRecordsTheMarksItDrops:
    def test_a_mark_is_recorded_with_its_label_and_the_letters_around_it(self):
        spans = [
            Span("mindfulness.", 56, 355, BODY_SIZE),
            Span("3", 114, 358, MARK_SIZE),
            Span("This is the next sentence.", 130, 355, BODY_SIZE),
        ]
        marks = _dropped_marks("   mindfulness.3 This is the next sentence.", spans)
        assert marks == [DroppedFootnoteMark(0, "3", "mindfulness", "thisisthenextsen")]

    def test_the_context_goes_across_the_lines(self):
        spans = [
            Span("the Abhidhamma", 56, 355, BODY_SIZE),
            Span("12", 140, 358, MARK_SIZE),
            Span("section", 150, 355, BODY_SIZE),
            Span("of the Pali", 56, 341, BODY_SIZE),
        ]
        marks = _dropped_marks("the Abhidhamma12 section\nof the Pali", spans)
        assert [(mark.label, mark.letters_before) for mark in marks] == [
            ("12", "theabhidhamma")
        ]
        assert marks[0].letters_after == "sectionofthepali"

    def test_a_page_without_mark_records_nothing(self):
        spans = [Span("A line.", 56, 355, BODY_SIZE)]
        assert _dropped_marks("A line.", spans) == []


class TestThePlacerPutsTheMarksInTheSentences:
    MARK = DroppedFootnoteMark(0, "3", "mindfulness", "thisisthenextsen")

    def _sentences(self, document):
        return [
            sentence
            for paragraph in document.get_chapters()[0].get_sublevels()
            for sentence in paragraph.get_sentences()
        ]

    def test_a_mark_at_the_end_of_a_sentence_belongs_to_it(self):
        document = _document(["It is mindfulness.", "This is the next sentence."])
        _place(document, [self.MARK])
        first, second = self._sentences(document)
        assert first.dropped_footnote_marks == ((3, "3"),)
        assert second.dropped_footnote_marks == ()

    def test_a_mark_in_the_middle_of_a_sentence_follows_its_word(self):
        document = _document(["The mindfulness this is the next sentence."])
        _place(document, [self.MARK])
        assert self._sentences(document)[0].dropped_footnote_marks == ((2, "3"),)

    def test_the_flow_given_is_left_as_it_is_and_so_is_it_without_marks(self):
        flow = FlowReader.read(_document(["It is mindfulness."]))
        placed = DroppedFootnoteMarkPlacer().place(flow, [self.MARK])
        assert placed.blocks[1].sentences[0].dropped_footnote_marks == ((3, "3"),)
        assert flow.blocks[1].sentences[0].dropped_footnote_marks == ()
        assert DroppedFootnoteMarkPlacer().place(flow, []) is flow

    def test_a_mark_that_is_not_found_is_not_written(self):
        document = _document(["Nothing to see."])
        _place(document, [self.MARK])
        assert self._sentences(document)[0].dropped_footnote_marks == ()

    def test_the_marks_are_found_in_their_order(self):
        marks = [
            DroppedFootnoteMark(0, "1", "firstword", "thenmore"),
            DroppedFootnoteMark(0, "2", "secondword", "thenmore"),
        ]
        document = _document(["First word then more.", "Second word then more."])
        _place(document, marks)
        first, second = self._sentences(document)
        assert first.dropped_footnote_marks == ((2, "1"),)
        assert second.dropped_footnote_marks == ((2, "2"),)


class TestAMarkThatEndsTheTextOfASection:
    """The text after the mark is the title of the next section, a caption, a
    table: none of the sentences."""

    MARK = DroppedFootnoteMark(0, "1", "tothethreshold", "meditationthescien")

    def _sentences(self, document):
        return [
            sentence
            for paragraph in document.get_chapters()[0].get_sublevels()
            for sentence in paragraph.get_sentences()
        ]

    def test_the_letters_before_the_mark_find_it(self):
        document = _document(["It is close to the threshold."], ["Another text."])
        _place(document, [self.MARK])
        first, second = self._sentences(document)
        assert first.dropped_footnote_marks == ((6, "1"),)
        assert second.dropped_footnote_marks == ()

    def test_the_letters_before_are_looked_for_after_the_previous_mark_only(self):
        earlier = DroppedFootnoteMark(0, "1", "tothethreshold", "headingnotfound")
        later = DroppedFootnoteMark(0, "2", "anothertext", "nextword")
        document = _document(
            ["It is close to the threshold."], ["Another text. Next word."]
        )
        _place(document, [later, earlier])
        first, second = self._sentences(document)
        assert first.dropped_footnote_marks == ()
        assert second.dropped_footnote_marks == ((2, "2"),)


class TestAMarkWhoseLettersBeforeAreNoLongerThere:
    """The letters before the mark end a title, or the book fixed a typo among
    them: the letters after it find it."""

    def _sentences(self, document):
        return [
            sentence
            for paragraph in document.get_chapters()[0].get_sublevels()
            for sentence in paragraph.get_sentences()
        ]

    def test_a_mark_that_follows_a_title_and_a_first_word(self):
        mark = DroppedFootnoteMark(0, "1", "ceconsciousness", "consistsofwhatev")
        document = _document(["Consciousness consists of whatever we experience."])
        _place(document, [mark])
        assert self._sentences(document)[0].dropped_footnote_marks == ((1, "1"),)

    def test_a_mark_after_a_word_that_the_book_fixed(self):
        mark = DroppedFootnoteMark(0, "3", "innateprograming", "whichiscontinu")
        document = _document(["Our innate programming, which is continually felt."])
        _place(document, [mark])
        assert self._sentences(document)[0].dropped_footnote_marks == ((3, "3"),)

    def test_the_letters_after_are_looked_for_after_the_previous_mark_only(self):
        earlier = DroppedFootnoteMark(0, "1", "zzzzzzzzzzzzzzzz", "latertext")
        later = DroppedFootnoteMark(0, "2", "yyyyyyyyyyyyyyyy", "firsttext")
        document = _document(["First text.", "Later text."])
        _place(document, [earlier, later])
        first, second = self._sentences(document)
        # The first mark ends the first sentence (the letters after it start the
        # second); the second finds its letters before that position only
        assert first.dropped_footnote_marks == ((2, "1"),)
        assert second.dropped_footnote_marks == ()


class TestTheNoteIsWrittenWithTheDebugComments:
    COMMENT = "<!-- Converter note: footnote 3 dropped -->"

    def _document_with_a_mark(self):
        document = _document(["It is mindfulness.", "This is the next sentence."])
        _place(
            document, [DroppedFootnoteMark(0, "3", "mindfulness", "thisisthenextsen")]
        )
        return document

    def test_the_comment_stands_where_the_mark_was(self):
        markdown = _markdown(self._document_with_a_mark(), page_markers=True)
        assert (
            f"It is mindfulness. {self.COMMENT} This is the next sentence." in markdown
        )

    def test_nothing_is_written_without_the_debug_comments(self):
        markdown = _markdown(self._document_with_a_mark(), page_markers=False)
        assert "footnote" not in markdown
        assert markdown.endswith("It is mindfulness. This is the next sentence.")

    def test_a_mark_before_the_first_word_is_written_before_it(self):
        sentence = Sentence("Word here.", PageLayout(1, 0))
        sentence.dropped_footnote_marks = ((0, "7"),)
        assert MarkdownWriter.words_with_notes(sentence)[0].startswith("<!--")
        assert sentence.text == "Word here."
