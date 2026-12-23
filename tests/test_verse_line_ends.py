"""The rule VerseLineEndsAreKept: the lines of a stanza stay lines in the markdown."""

from mdutils.mdutils import MdUtils

from pdf_to_markdown import (
    FlowSentence,
    MarkdownWriter,
    PageLayout,
    Paragraph,
    Sentence,
    SentenceBreaker,
    TypoRuleRegister,
)

PAGE = PageLayout("1", 0)
STANZA = (
    "If those whose lord is Death himself,\n"
    "          Ruler of the three worlds, without a master,\n"
    "          Sleep soundly like true [vanquishers],\n"
    "          What could be more improper?"
)


def _paragraph(*sentences):
    paragraph = Paragraph(PAGE)
    for text, line_ends in sentences:
        paragraph.add_sublevel(Sentence(text, PAGE, frozenset(line_ends)))
    paragraph.renumber_sublevels()
    return paragraph


def _written(paragraph):
    return MarkdownWriter(MdUtils(file_name="unused")).paragraph_lines(paragraph)


class TestSentenceBreaker:
    def test_the_texts_are_those_of_the_folded_paragraph(self):
        with_line_ends = SentenceBreaker.break_into_sentences_with_line_ends(STANZA)
        assert [text for text, _ in with_line_ends] == (
            SentenceBreaker.break_into_sentences(STANZA)
        )

    def test_a_line_end_inside_a_sentence_follows_its_word(self):
        sentences = SentenceBreaker.break_into_sentences_with_line_ends(
            "The line\n   is cut\n   twice."
        )
        assert sentences == [("The line is cut twice.", frozenset({1, 3}))]

    def test_a_line_end_between_two_sentences_follows_the_last_word(self):
        sentences = SentenceBreaker.break_into_sentences_with_line_ends(
            "It ends.\n  Next one."
        )
        assert sentences == [
            ("It ends.", frozenset({1})),
            ("Next one.", frozenset()),
        ]

    def test_a_paragraph_on_one_line_has_no_line_end(self):
        sentences = SentenceBreaker.break_into_sentences_with_line_ends(
            "It ends. Next one."
        )
        assert [ends for _, ends in sentences] == [frozenset(), frozenset()]

    def test_a_framed_sentence_keeps_its_line_ends_on_its_words(self):
        (framed, line_ends), *_ = SentenceBreaker.break_into_sentences_with_line_ends(
            "'John saw\n James' cat."
        )
        words = framed.split()
        assert [words[index] for index in line_ends] == ["saw"]


class TestSentence:
    def test_following_a_sentence_shifts_its_line_ends(self):
        head = FlowSentence("one two", PAGE, frozenset({0}))
        joined = head.followed_by(FlowSentence("three four", PAGE, frozenset({1})))
        assert joined.text == "one two three four"
        assert joined.line_end_after_words == frozenset({0, 3})
        assert head.text == "one two"


class TestMarkdownWriter:
    def test_each_line_of_the_stanza_is_written_on_its_own_line(self):
        sentences = SentenceBreaker.break_into_sentences_with_line_ends(STANZA)
        paragraph = _paragraph(*sentences)
        assert _written(paragraph).split("\n") == [
            "If those whose lord is Death himself,  ",
            "Ruler of the three worlds, without a master,  ",
            "Sleep soundly like true [vanquishers],  ",
            "What could be more improper?",
        ]

    def test_the_last_line_has_no_hard_break(self):
        paragraph = _paragraph(("one two", {0}))
        assert _written(paragraph) == "one  \ntwo"

    def test_a_paragraph_without_line_end_is_written_as_before(self):
        paragraph = _paragraph(("one two.", ()), ("Three four.", ()))
        assert _written(paragraph) == "one two. Three four."

    def test_a_line_end_after_a_sentence_breaks_the_line_there(self):
        paragraph = _paragraph(("One two.", {1}), ("Three four.", ()))
        assert _written(paragraph) == "One two.  \nThree four."


class TestRule:
    def test_the_rule_is_registered_and_configurable(self):
        rule = TypoRuleRegister.default().get("VerseLineEndsAreKept")
        assert rule.configurable
