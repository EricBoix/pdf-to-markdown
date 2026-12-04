# Possible rules

A typographic convention is local to a book: a rule can hold for one book and
fail for another, so none is assumed for all of them. This file lists the
candidate rules, the ones that no code relies on yet, with the evidence found
for and against each. Nothing is claimed that was not read on a page.

When code relies on a rule, it becomes a class of `pdf_to_markdown.typo_rules`
and moves to [rules_configurable.md](rules_configurable.md). The rules that hold
for every book, by design, are in [rules_implicit.md](rules_implicit.md).

A rule is named by a slug, which is the name of its class. There is no number
and no order among the rules.

The evidence that depends on a given book (which pages, which quotes) belongs
to that book, with the structural information that declares its rules. Only
what holds across books, or what is measured, is kept here.

## IndentedTailStartsParagraph

A first-line indent begins a new paragraph.

- **Status:** not used by the code. The extractor records the indentation it
  removes (`removed_first_line_indentations`, `ExtractedPage`), but only
  `TableExtractor` reads it. The paragraph merger ignores it. Nothing says yet
  that the layout text gives a usable indent against the margin of the page.
- **Not universal:** a book may indent no paragraph, or all of them.
- **Seen:** a paragraph opening a page with a first-line indent, after a
  paragraph ending with a footnote number, was a new paragraph and not a
  continuation.
- **Spike (done):** the layout text of pypdf gives a usable indent. The margin
  of a page is the most common indentation of its long lines (at least 40
  characters); the indent of a line is read against it. The first line of the
  text starting a page is looked for in the layout text of that page; it is
  "indented" when it starts at least two spaces to the right of the margin,
  "at the margin" when it starts within one space of it. Counts on the three
  books converted so far, at the page breaks where a merge can take place (the
  first text of a chapter or sub-chapter, a paragraph preceded by a title or
  a table, and the captions of removed pictures that were seen on a page are
  left out):

  | Book | new, indented | new, margin | new, margin, seen | cannot start |
  | --- | --- | --- | --- | --- |
  | first | 97 | 66 | 3 | 9 |
  | second | 1 | 12 | 0 | 5 |
  | third | 30 | 11 | 0 | 2 |

  | Book | merged, margin | merged, indented |
  | --- | --- | --- |
  | first | 171 | 12 |
  | second | 1 | 0 |
  | third | 58 | 0 |

  "new": the first text of the page starts a paragraph of its own. "merged": it
  continues the paragraph above. "new, margin, seen": a page opening at the
  margin that was looked at on the page and should have continued the paragraph
  above. "cannot start": the last sentence above is unfinished or the text
  starts with a lowercase letter, so it cannot be the start of a paragraph (in
  the second and third books these are lines of the title pages). Not in the
  tables: the lines that the text could not be found on, and the lines
  outdented by three or more spaces, which are unexplained.
- **Direction:** a continuation of a paragraph is almost never indented. In a
  book that indents its paragraphs, a page opening at the margin continues the
  paragraph above, even when the last sentence above is finished and the text
  starts with a capital (two such pages in the first book, which the rule
  `CompleteHeadUppercaseTailStartsParagraph` split). The indent is thus a signal
  in both ways. The second book indents nothing: the indent says nothing there.
- **Seen on a page:** the first book has 12 page breaks where the text was
  merged although the first line of the page is indented. One was looked at (a
  pull quote attribution ending a page, without terminal punctuation, glued to
  the indented paragraph opening the next page: "...Nash So let go of
  expectations..."): a false merge that the indent would have prevented, by the
  rule deciding before `UnpunctuatedHeadContinues`. The others were not looked
  at.
- **Against the declarations of the pages:** a book flags a page
  `paragraph_fits_on_page` to say that its last paragraph is not continued on
  the next page. The flags whose next page opens with an indented line are the
  ones the rule would make redundant: 5 of 51 in the first book, 2 of 8 in the
  second (where the indent says nothing), 26 of 46 in the third. The flags
  whose next page opens at the margin (39, 3 and 9) are what only a human knew.
  Not counted: the flags that the other merge rules would already make
  redundant (a complete last sentence and an uppercase start), and the flags
  whose line was not found (5, 3 and 7), or whose next page opens a chapter (2
  in the third book) or has no paragraph (1).
- **Next:** the rule needs the indent of the first line of a page against its
  margin, kept by the extractor (today only the stripped width of the first
  line is kept, and a running header removed afterwards by a book moves the
  first line), and an order among the merge rules (an indented tail decides
  before the others).

## DigitsAfterPunctuationAreFootnotes

Digits right after sentence punctuation are footnote numbers (as in
"...in the same system.11").

- **Status:** documentation only, not a class and not declarable. The converter
  no longer tolerates such digits after the terminal punctuation of the last
  sentence of a page: the size of the number tells a footnote reference
  (`FootnoteReferenceIsSetInASmallerSize`).
- **Followed:** in one of the books converted so far, 239 spans are footnote
  references: superscript, smaller than the text (size 10.8 against 14.4) and
  coloured. 160 follow `. ! ?`.
- **Not covered by this shape:** in that book, 20 follow a closing quote or
  bracket (")17"), 25 follow `, ; :` ("seven years,2") and 34 follow a letter
  ("absorption7"). The digits-after-punctuation shape covers 160 of the 239
  footnote references.
- **Unknown for the other books:** in two other books no digit span follows
  sentence punctuation, so the rule never fires there.
- **Risk:** a sentence cut right after a decimal number ("...costs 3.5") has the
  shape of a footnote reference. None was seen so far.

## TypographySignalsIdentifyFootnotes

The font size, the superscript flag and the colour of a span identify a
footnote reference, whatever the characters around it.

- **Status:** used for the last sentence of a page, by
  `FootnoteReferenceIsSetInASmallerSize`. The text extractor reads the layout
  text of pypdf and discards size, flags and colour before any decision is made:
  only the size is kept, with the fonts of the fragments.
- **Available:** in the book of the 239 spans above.
- **Absent after sentence punctuation:** in the two other books.
- **Spike (done):** the visitor that `TextExtractor._keep_fonts` already passes
  to pypdf gives the size of each span (the font size times the scale of the
  text matrix and of the current matrix), so the extraction path need not
  change. Digit-only spans smaller than 85% of the body size of their page, with
  text before them, counted on the three books converted so far:
  - first book: 239 spans (size 10.8 against 14.4, a ratio of 0.75), the same
    239 as above. By what precedes them: 160 sentence punctuation, 23 other
    punctuation, 20 closing quote or bracket, 34 letter, 2 digit (a source
    reference in the notes at the end of the book, size 12, not a footnote
    reference);
  - second book: 111 spans (9 against 11.5, a ratio of 0.8), none of them a
    footnote reference: the page numbers of the table of contents and of the
    running header, after a letter, a bar or a question mark;
  - third book: none.
- **Size is not enough:** the table of contents of the second book is as small
  as the footnote references of the first. The superscript flag is not
  available: in the first book all 239 spans stand on the baseline of the text
  before them in the text matrix that pypdf reports (the rise operator is not
  applied), and the colour is not given to the visitor. A size rule needs the
  structural information to name the size (as `title_fonts` does), or a
  position of the span in the text of the page.
- **Done:** the rule `FootnoteReferenceIsSetInASmallerSize` (see
  [rules_configurable.md](rules_configurable.md)) replaces the digit tolerance of
  `TypoRuleForMerge.TERMINAL_PUNCTUATION`. The references stay in the text.

## Found by reading the converter

What follows was found by reading the modules of the package and the hooks a
book supplies (not by measuring a book): every behaviour that rests on a belief
about typography. Each entry is a candidate. Nothing changes in the code until
each one is accepted, rejected or split. An accepted entry becomes a class with
an action site and a trap, like the rules of
[rules_configurable.md](rules_configurable.md).

For each entry: the statement, where the code acts, its status (**hardwired**:
the same for every book; **declared**: the book says it, as data or as a pattern
of its own code, without going through `valid_rules`; **not used**), and what
accepting it would mean. A "proposal" has been accepted by the owner of the
project; it is carried out one rule at a time, each in its own change.

Already carried out, they moved to [rules_configurable.md](rules_configurable.md):
`SpacedEllipsisIsAnEllipsis`, `LayoutTextCarriesIndentationAndColumns`,
`BlockquoteRepeatingParagraphIsDropped`,
`NumberedItemStartingAPageIsNotAContinuation`,
`TableRowCutHasEmptyCellAndLowercaseStart`, `DiacriticsFoldToBaseLetters` and
`SmileyGlyphsFoldToAnEmoticon`. The proposals to keep as a fact (`TabsAreSpaces`,
`TypographicQuotesAndDashesFoldToAscii`, `NewlineInTextIsLineFolding`,
`LineEndingHyphenJoinsTheWordInTableCells`, `WordTerminalApostropheIsAmbiguous`,
`ParagraphMayContinueOnTheNextPageUnlessDeclared`) moved to
[rules_implicit.md](rules_implicit.md), and so did
`TableBetweenInterruptsTheTextFlow`,
`UppercaseNameSplitAcrossLinesIsOneWord` and
`SentencesEndWhereTheEnglishTokenizerSaysSo`, which are classes of the package.

### Hardwired: the characters

### Hardwired: the text of a paragraph

### Hardwired: the extraction

#### PageTextLeadingWhitespaceIsMargin

The whitespace before the first line of a page is the margin of the page, not
text, and is stripped.

- **Where:** `StructuralInfoBase.strip_page_text_leading_whitespace` (default
  `lstrip`), whose result `TextExtractor` compares with the original to record
  `removed_first_line_indentations`.
- **Status:** hardwired by default, overridable by a book that needs the indent
  of the first line (a pull quote or a centered title at the very top of a
  page).
- **Proposal:** the override is the book saying "the indent of the first line of
  a page carries information": the same belief as
  `IndentedTailStartsParagraph`. Decide them together.

### Hardwired: the page breaks and the tree

#### TableColumnsAreSeparatedByGutters

The columns of a table are the stretches of the layout text separated by a gutter
of at least a declared width of blank positions, the same on every line.

- **Where:** `TableLayoutParser._find_column_starts`, the width being declared
  by each table.
- **Status:** declared (width and patterns of each table).
- **Proposal:** none: it is a parameter of a table, not a belief of the book.

### Declared by the book, as patterns or hooks

The package cannot hold these (it knows no book). It can name the belief, so
that a book declares it as a rule instead of burying it in a pattern.

#### ChapterTitleStartsThePage

A page opens a chapter when the title pattern appears within the first characters
of its text, and the title is the very start of the page text. A page can be
declared to open a chapter, or not to.

- **Where:** `ChapterSplitter.holds_new_chapter`, `get_chapter_name`,
  `extract_chapter_name`; page keys `type`, `chapter_info`, `no_new_chapter`.
- **Status:** declared (a pattern, a distance, and per-page declarations).
- **Proposal:** leave as data: it is the structure of the book.

#### IndentedLineStartsParagraph

Inside a page, a line starting with a given indentation (four spaces, according
to the documentation of `TextSanitizer`) starts a new paragraph.

- **Where:** the paragraph breaking pattern of the splitter of a book
  (`ParagraphAndBlockquoteSplitter`); the documentation of
  `TextSanitizer.normalize_newlines_and_multiple_whitespaces` states it.
- **Status:** declared, as a regular expression of the book.
- **Why it matters:** this is the rule `IndentedTailStartsParagraph`, applied
  inside a page and not across a page break. The merge across a page break
  ignores the indent that the same book uses inside the page, because the
  indent of the first line of a page is stripped (see
  `PageTextLeadingWhitespaceIsMargin`). The two belong together.
- **Proposal:** one rule (`IndentedLineStartsParagraph`), whose action sites
  are the paragraph breaking pattern and `ParagraphMerger._continues`.

#### PullQuoteIsRecognizedByItsIndentation, SectionTitleIsRecognizedByItsCentering

A pull quote is recognized by a deeper indentation, the title of a section by its
centering (patterns of the splitters of a book). A book that has them keeps the
indent of the first line of a page, to recognize them at the very top of it.

- **Where:** `ParagraphAndBlockquoteSplitter` (`blockquote_pattern`), the splitter
  of the level of the sections of the book (its pattern, a `level_splitters`
  entry) and the book override of `strip_page_text_leading_whitespace`.
- **Status:** declared, as patterns.
- **Proposal:** leave as patterns; mention them as the reason of the override.

### Declared by the book, as data

Not beliefs, so not rules: `typo_and_fix` (a regular expression and its fix, per
page), `dropped_sections` (titles), `table_declarations`, `table_row_continues`
(per page), `drop_page` (a page dropped without a test; see
`IllustrationRepeatingBodyIsDropped` for the pages that repeat the body),
`convert_to_logical_page_number` (the number printed on a page).

## Rejected as universal

- **A sentence is complete when it has a verb** (part of speech tagging).
  Rejected: the tagger misses the verb of an imperative sentence ("Seek
  forgiveness, and especially, forgive yourself.") and a footnote number after
  the punctuation made a complete sentence incomplete.
- **Monotone page markers prove the pages are right.** Rejected: markers can
  increase and still attribute a sentence to the wrong page (a title ending a
  page was attributed to the next one).
- **A table lies on one page.** Rejected: in one converted book, 27 table rows
  were attributed to the wrong page. See `TableRowIsOnItsPrintedPage` in
  [rules_implicit.md](rules_implicit.md).
