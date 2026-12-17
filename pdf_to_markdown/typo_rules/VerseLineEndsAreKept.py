from .TypoRule import TypoRule


class VerseLineEndsAreKept(TypoRule):
    """A line end inside a paragraph is a line end of the text (verse): the lines
    of a stanza, of a poem or of an address are written one per line, with a
    markdown hard break (two trailing spaces), instead of being folded into a
    single line as the lines of running text are.

    The text of a sentence does not change (its words are those of the folded
    text, a graph extraction reads the same sentences): the converter only
    remembers after which words the printed text went to the next line (see
    Sentence.line_end_after_words) and the markdown writer breaks the line there,
    the lines being indented as the paragraph is (under the marker of a list
    item). A paragraph that is written with such breaks is never re-wrapped to a
    maximum line length (see LineWrapper).

    Action sites: DocumentBuilder.break_paragraph_into_sentences (the line ends of
    the sentences are kept only when the rule holds) and
    MarkdownWriter.paragraph_lines. Only the paragraphs are concerned, not the
    blockquotes, the captions nor the tables.
    Trap: the number of line ends of each paragraph written is reported (debug).
    """

    # The two spaces that end a line of the markdown (a hard break)
    HARD_BREAK = "  "
