# Implicit rules

Design choices of pdf-to-markdown that hold for every book. A document never
declares them: they are always true. They are classes of
`pdf_to_markdown.typo_rules` (with `configurable = False`) so that the rules that
the code follows are all named, in one place, and can be discussed.

The rules that depend on the book are in
[rules_configurable.md](rules_configurable.md) and
[rules_possible.md](rules_possible.md).

## LevelIsOnItsPrintedPage

A level (a chapter, a sub-chapter, a section...) belongs to the page where the
PDF prints its name, never to the page of its body. A reader who cites a level
must land on its exact page.

- **Met by the code:** yes. When the name of a level is the last line of a page,
  the level breaker carries it over to the next page to break the text it names
  (`LevelBreaker.break_into_sublevels`, at every depth of the hierarchy of the
  book: a level that is not the top one hands the name back to the level that
  holds it, which prepends it to the text of the next page); the level is then
  given the page where its name is printed, and its text keeps the page it is
  printed on.
- **Action site:** `LevelBreaker.break_into_sublevels` asks the rule
  (`LevelIsOnItsPrintedPage.page_of_level`) for the page of the level; the rule
  comes from the rule register of the structural information.
- **Trap:** `LevelIsOnItsPrintedPage.contradicted_by` warns when the level is
  not on the page of its name. It runs where the rule acts: it cannot see a
  level that other code put on a wrong page (only the oracle can, partially).

## TableRowIsOnItsPrintedPage

Each row of a table belongs to the page where the PDF prints it.

- **Met by the code:** not yet. A `Table` carries a single page, so the rows of
  a table cut by a page break are attributed to the page where the table starts.
  Splitting a table per page is not planned yet.
- **Action site:** none, no code acts on it yet. The rule is registered and
  documented so that the gap is named; the test
  `tests/test_typo_rules_are_used.py` lists it as the one rule without an action
  site.

## MergeNeverCrossesAChapterOrSubChapter

A paragraph is never merged with a paragraph of another chapter or sub-chapter:
the first text of a chapter or of a sub-chapter starts a paragraph, whatever the
page break before it looks like.

- **Met by the code:** yes.
- **Action sites:** `ParagraphMerger._page_breaks_to_mend` (a page followed by a
  page that opens a chapter is no page break to mend) and
  `ParagraphMerger._merge_across_page_break` (two paragraphs that are not owned
  by the same level are not merged), both through
  `MergeNeverCrossesAChapterOrSubChapter`.
- **Trap:** the second site reports a merge that the typographic rules asked for
  and that this rule refused (a warning naming both pages).
- **Not part of it:** a table standing between two paragraphs of
  the same level also prevents the merge: see
  `TableBetweenInterruptsTheTextFlow`.

## TableBetweenInterruptsTheTextFlow

When a table comes between the last paragraph of a page and the
first of the next one, the two paragraphs are not merged: a sentence announcing
a table ("... align:") is not continued by the paragraph that comments it.

- **Met by the code:** yes.
- **Action site:**
  `ParagraphMerger.reconstitute_paragraphs_spreading_over_two_pages`, which
  asks the rule before any merge rule.
- **Trap:** none, the rule only withholds a merge.

## UppercaseNameSplitAcrossLinesIsOneWord

A newline between two capital letters, the second followed by a capital letter,
is a split inside one word of a title in capitals ("GET" "TING"): the two pieces
are glued. A capitalized word that starts a line ("INTERLUDE" "Conscious") is
not glued to the word above it.

- **Met by the code:** yes. None of the three books converted so far holds such
  a name: the rule is kept as a fact of the extractor and watched by its trap.
- **Action sites:** `LevelBreaker` (the names of the sub-levels) and
  `DocumentBreaker` (the names of the chapters), through
  `TextSanitizer.normalize_chapter_name`, which asks the rule.
- **Trap:** a glued word longer than 20 letters, which no word of a title is
  expected to be, is reported with the name it stands in: two words that stood on
  two lines ("THE" "BREATH") are glued just the same, and nothing else tells them
  from a split word.

## SentencesEndWhereTheEnglishTokenizerSaysSo

The boundaries between the sentences of a paragraph are those that the sentence
tokenizer of NLTK finds for the language of the book. The slug keeps the name the
rule was accepted under: English is the default.

- **Met by the code:** yes.
- **Declaration:** the class attribute `language` of the structural information,
  as NLTK names a language (`"english"` by default). It is not in `valid_rules`:
  the rule always holds, the language is a fact of the book.
- **Boundary:** only the cutting of the sentences follows the language. The
  marks that tell a sentence is complete when a page breaks
  (`TypoRuleForMerge.TERMINAL_PUNCTUATION`) are those of the Latin scripts for
  every language. `MarkdownToDocument` (a book that is already Markdown) cuts
  its sentences in English.
- **Action site:** `DocumentBuilder.break_paragraph_into_sentences`, which asks
  the rule; the rule gives the language to `SentenceBreaker`.
- **Trap:** a language for which NLTK has no tokenizer is refused, naming it,
  when the rule is built.

## Facts the code relies on

These are not rules: the converter is built on them.

- A newline inside the text of a paragraph or of a sentence is a line wrap and
  becomes a space; runs of whitespace become one space
  (`TextSanitizer.normalize_newlines_and_multiple_whitespaces`). A hyphen ending
  a line stays in the running text with a space after it ("non- perceiving"),
  whereas the cells of a table glue the two pieces of a hyphenated word
  (`TableLayoutParser.join_wrapped_text`): nothing tells a hyphen added by the
  typesetter from the hyphen of a compound word, and both are glued there. Kept
  as documentation until a counter-example is seen.
- A letter followed by an apostrophe and a space, in a sentence that opens with
  an apostrophe, may be a possessive or a closing quote: the sentence is framed
  with mismatch markers instead of being guessed
  (`TextSanitizer.frame_sentences_if_unbalanced`, called by `SentenceBreaker`).
  The decision is not to decide, and to say so.
- A page that declares nothing may end with a paragraph (or a blockquote) that
  the next page continues (`ParagraphMerger._page_requires_paragraph_continuation`,
  `_page_requires_blockquote_continuation`). A page flagged
  `paragraph_fits_on_page` or `blockquote_fits_on_page` is the declared
  exception. The merge rules then decide whether the paragraph really continues.

- The output markdown carries no typography (no bold, no size, no superscript).
- A tab in the text of a page stands for a space (`TextExtractor.extract_all`).
- Curly quotes, the em dash (to "--"), the en dash (to "-") and the horizontal
  ellipsis (to "...") are folded to ASCII (`TextSanitizer.sanitize_characters`).
  The folding is many-to-one: the right single quotation mark is both a closing
  quote and an apostrophe, and cannot be told apart afterwards.
- A sentence belongs to the page where it starts.
- The blockquotes are ignored when looking for the first or last paragraph of a
  page: they are floating boxes, not part of the running text.
