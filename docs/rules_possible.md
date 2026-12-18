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

Moved to [rules_configurable.md](rules_configurable.md): the code relies on it.
What was measured is kept here.

- **Not universal:** a book may indent no paragraph, or all of them. The second
  book indents nothing: the indent says nothing there.
- **Spike on the first book (annotated by hand):** pages are the keys of
  `pages_info` (0-based), a break reads head page→tail page. Of the 24 breaks
  where the tail opens at the margin after a finished sentence, 6 continue the
  paragraph above (65→66, 83→84, 89→90, 154→155, 278→279, 448→449) and 18 do
  not (10 items of an implicit list, 4 section headers, a numbered item, a lettered
  item and 2 plain new paragraphs). Of the 13 breaks that the converter merged
  with an indented tail, 2 were false merges where the tail has a first-line
  indent (116→117 and 370→371, after the title of a dropped illustration):
  these are what the rule fixes. A block indent inside a sentence is a right
  merge (295→296, 500→501), and the wrapped line of an endnote with a
  hanging indent (503→504) is a right merge too.
- **Indent:** the first lines of the pages of the first book read by the layout
  text: the first line of a paragraph stands about 3 whitespaces to the right of
  the line below it. A block indent (an implicit list) or a hanging indent (the
  notes) is read against the other lines: the comparison of two lines of a page
  is what keeps the rule from reading them as a first-line indent.
- **Against the declarations of the pages:** a book flags a page
  `paragraph_fits_on_page` to say that its last paragraph is not continued on
  the next page. The flags whose next page opens with an indented line are the
  ones the rule makes redundant: 5 of 51 in the first book, 2 of 8 in the
  second (where the indent says nothing), 26 of 46 in the third. The flags
  whose next page opens at the margin (39, 3 and 9) are what only a human knew.
  Not counted: the flags that the other merge rules would already make
  redundant (a complete last sentence and an uppercase start), and the flags
  whose line was not found (5, 3 and 7), or whose next page opens a chapter (2
  in the third book) or has no paragraph (1). A flag is removed only when the
  conversion stays byte-identical without it.

## MarginStartContinues

A first line at the margin continues the paragraph above.

- **Status:** rejected. A page opening at the margin continues the paragraph
  above in only 6 of the 24 breaks of the first book where it follows a
  finished sentence (evidence in the annotation file of that book): the others
  are items of lists, section headers, numbered or lettered items and plain new
  paragraphs. A rule saying "continues" would merge them.

## PageStartingInALeadFontIsNotAContinuation

A page opening with a bold, a semibold or a 23 pt first fragment does not
continue the paragraph above.

- **Status:** parked: no rule depends on it. In the first book, 14 of the 17
  breaks at the margin that do not continue start in such a font (the bold lead
  word of an item of a list, a section header), and none of the 6 that do. The
  lists of a book are declared instead (`implicit_list_declarations`, see
  [implicit_lists.md](implicit_lists.md)): the font would only help to find them.
- **Limit:** 3 of the 235 breaks inside a sentence also start in such a font:
  the rule would apply only after a finished sentence.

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
- **Spike (done):** the visitor that `TextExtractor` passes to pypdf
  (`FragmentReader` now) gives the size of each span (the font size times the
  scale of the text matrix and of the current matrix), so the extraction path
  need not change. Digit-only spans smaller than 85% of the body size of their
  page, with text before them, counted on the three books converted so far:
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
  structural information to name the size (as the style `title` of the
  geometry does), or a position of the span in the text of the page.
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
  `IndentedTailStartsParagraph`. Decide them together. The rule
  `IndentedTailStartsParagraph` now reads the first lines of the layout text
  before they are stripped (`PageTopLinesRegistry`), so it does not need the
  override: this entry stays parked.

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
  `PageTextLeadingWhitespaceIsMargin`). The two belong together. Across a page
  break the rule `IndentedTailStartsParagraph` now reads the indent (see
  [rules_configurable.md](rules_configurable.md)); inside a page this entry
  stays parked.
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
(per page), `drop_page` (a page dropped without a test, which leaves the note
`<!-- Converter note: page dropped, page reader=... pdf=... -->` where it was
when the debug comments are on; see `IllustrationRepeatingBodyIsDropped` for the
pages that repeat the body),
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
