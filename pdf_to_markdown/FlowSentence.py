from dataclasses import dataclass

from .PageLayout import PageLayout


@dataclass(frozen=True)
class FlowSentence:
    """A sentence of the flow of blocks (see Flow): what the model keeps of a
    sentence (see Sentence), without its number nor its parent, as a value."""

    text: str
    page_layout: PageLayout
    # The indexes of the words (as str.split() counts them in the text) that a
    # line end of the printed text follows (rule VerseLineEndsAreKept)
    line_end_after_words: frozenset[int] = frozenset()
    # The footnote marks that the rule FootnoteMarkIsDropped dropped from the
    # text, each as (the number of words that precede it, what it said); empty
    # until DroppedFootnoteMarkPlacer has placed them
    dropped_footnote_marks: tuple[tuple[int, str], ...] = ()

    def followed_by(self, other: "FlowSentence") -> "FlowSentence":
        """The sentence that a page break cut in two, put together again: this
        one, then the other, as Sentence.append does (the words of the other come
        after the words of this one: so do their line ends and footnote marks)."""
        words_before = len(self.text.split())
        return FlowSentence(
            self.text + " " + other.text,
            self.page_layout,
            self.line_end_after_words
            | frozenset(words_before + word for word in other.line_end_after_words),
            self.dropped_footnote_marks
            + tuple(
                (words_before + word_count, label)
                for word_count, label in other.dropped_footnote_marks
            ),
        )
