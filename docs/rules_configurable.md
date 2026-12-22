# Configurable rules

The typographic rules that code relies on and that a book declares. A document
declares them in the rule configuration section of its structural information
(a class derived from `StructuralInfoBase`):

```python
class StructuralInfo(StructuralInfoBase):
    valid_rules = frozenset({"LowercaseTailContinues", "UnpunctuatedHeadContinues"})
    rejected_rules = frozenset()
```

A rule can be in one of three states for a document:

- `HOLDS`: the rule is in `valid_rules`. The code acts on it and checks it.
- `DOES_NOT_HOLD`: the rule is in `rejected_rules`. The code ignores it.
- `UNKNOWN`: the rule is in neither. The code ignores it. Declaring nothing
  never changes what the converter does.

An unknown name, a name in both sets, or the name of an implicit rule makes the
structural information fail at construction.

A rule declared by mistake is detected: each rule that holds is also asked whether
a page break contradicts it, and the converter warns about it (the logger
`pdf_to_markdown`, see `DiagnosticsReporter`). The warning never changes the
conversion.

The candidate rules are in [rules_possible.md](rules_possible.md), the rules that
hold for every book in [rules_implicit.md](rules_implicit.md).

## Rules deciding whether a page continues a paragraph

`ParagraphMerger` looks at the last sentence of the head (what ends a page) and
the first sentence of the tail (what starts the next one). It asks the rules that
hold, in the order below. The first verdict that is not "no opinion" decides.
When no rule decides, the paragraphs are not merged: a false split leaves a
paragraph in two pieces, a false merge glues a sentence onto another page (a
design preference, not a rule).

A sentence is complete when it ends with `.`, `!`, `?` or an ellipsis, possibly
followed by closing quotes or brackets and by a footnote number.

### LowercaseTailContinues

A lowercase start on the next page continues the paragraph of the page before.

- **Code:** `typo_rules/LowercaseTailContinues.py`.
- **Trap:** a lowercase start after a complete last sentence.

### IndentedTailStartsParagraph

A first line indented against the rest of its own paragraph begins a new
paragraph: the text starting a page with such an indent does not continue the
last sentence of the page before. It is asked right after
`LowercaseTailContinues` (a cut sentence continues whatever the indent) and
before `UnpunctuatedHeadContinues`: the head of a page break can be the title of
a dropped illustration, which has no terminal punctuation.

- **Indent:** read in points from the geometry of the page
  (`FirstLineIndentationReader`). The first printed line of the page (found by
  its first letters) is indented when the left end of its text is at least
  `first_line_indent_in_points` (a whole number that the book declares in its
  `GeometryDeclaration`) to the right of the line below it. Two lines of the
  same page are compared. A margin start, a block indent (both lines indented
  alike) or a hanging indent says nothing. A book that holds the rule and
  declares no such number gets a warning (its trap) and the rule knows nothing.
- **Never says "continues":** a page that opens at the margin may continue the
  paragraph above or not (see `MarginStartContinues` in
  [rules_possible.md](rules_possible.md)).
- **Code:** `typo_rules/IndentedTailStartsParagraph.py`, asked in
  `ParagraphMerger._continues` for the paragraphs only (captions and blockquotes
  are indented by nature).
- **Trap:** an indented first line after a last sentence without terminal
  punctuation, followed by a text starting with a lowercase letter (a cut
  sentence cannot start a paragraph: the wrapped line of an endnote has a
  hanging indent). The warning is given even though `LowercaseTailContinues`
  decides first. A page whose first line cannot be found is traced in the debug
  log of a book that holds the rule.

### UnpunctuatedHeadContinues

A last sentence without terminal punctuation continues on the next page.

- **Code:** `typo_rules/UnpunctuatedHeadContinues.py`.
- **Trap:** an uppercase start after such a last sentence.

### CompleteHeadUppercaseTailStartsParagraph

A complete last sentence followed by an uppercase start on the next page begins
a new paragraph.

- **Code:** `typo_rules/CompleteHeadUppercaseTailStartsParagraph.py`.
- **Trap:** none yet: nothing in the text of the two sentences tells that such a
  page break is a continuation.

## ReadingOrderIsLineOrder

The reading order of a page is the extractor's line order (top to bottom, one text
flow). The converter relies on it wherever it reads the text of a page.

- **Exceptions inside it:** floats such as pull quotes and the text of an
  illustration, interleaved in line order inside a paragraph.
- **Code:** `typo_rules/ReadingOrderIsLineOrder.py`; action sites
  `PagePlacer` (order of the pages) and `TextExtractor` (order of the lines
  of a page). They get the rule from the structural information only when the
  document declares it.
- **Trap:** two checks.
  - `ReadingOrderIsLineOrder.order_violations`: the pages of the page breaks must
    strictly increase.
  - `ReadingOrderIsLineOrder.order_violations_of_page`: inside a page, the lines
    of the text go down the page. From the geometry aligned with the text, the
    highest baseline of a line may not be above the lowest baseline of the line
    before it by more than `baseline_tolerance` of the declaration of the page.
    The lines without geometry are left aside, and so is a page whose geometry
    cannot be read. It is reported as a warning naming the page and the two
    lines (action site `TextExtractor.extract_all`).

## SpacedEllipsisIsAnEllipsis

Dots separated by spaces (". . .") are one ellipsis, spelled "...". The sentence
tokenizer would otherwise cut it into one sentence per dot.

- **Code:** `typo_rules/SpacedEllipsisIsAnEllipsis.py`; action site
  `TextExtractor.extract_all`. Without the rule the dots are left as they are.
- **Trap:** the number of spaced ellipses of each page is reported (debug).

## LayoutTextCarriesIndentationAndColumns

The text extracted by pypdf in layout mode keeps what the patterns of a book read:
the indentation of a line, the centering of a title, the columns of a table.

- **Code:** `typo_rules/LayoutTextCarriesIndentationAndColumns.py`; action site
  `TextExtractor.extract_all`.
- **Trap:** a page that pypdf cannot extract in layout mode falls back to plain
  text: the converter warns, naming the page.

## BlockquoteRepeatingParagraphIsDropped

A pull quote made of one or more complete sentences of a paragraph of the same,
the previous or the next page is a duplicate and is dropped. The rule removes text
from the document.

- **Code:** `typo_rules/BlockquoteRepeatingParagraphIsDropped.py`; action site
  `BlockquoteDeduplicator`. Without the rule no blockquote is dropped.
- **Note:** a dropped blockquote leaves a converter note in the markdown, where
  it stood: `<!-- Converter note: redundant quote removed, page reader=123
  pdf=124 -->`, written with the page markers (debug comments), nothing
  otherwise. The deduplicator, on the flow of blocks, adds a record
  (`PageRecord` of kind `DROPPED_ELEMENT`: the page, and the blocks that stayed
  before and after it); `PagePlacer` places
  each as a page comment with a note, just before the element that followed the
  quote (after the one that preceded it when the quote ended its level). A quote
  on an earlier page than that element is noted before its page marker.
- **Trap:** each dropped blockquote is reported with its page (debug), and by its
  note in the markdown.

## NumberedItemStartingAPageIsNotAContinuation

The numbering of a document is trustworthy, its layout is not: a paragraph that
starts a page with the number following the last item above is the next item, not
the end of a cut paragraph; a numbering that restarts at 1 inside an open list is
a nested list; a paragraph between two items belongs to the item above.

- **Code:** `typo_rules/NumberedItemStartingAPageIsNotAContinuation.py`; action
  sites `ParagraphMerger` and the annotation of the numbered lists of a level
  (`ConverterBase` sets the flag of the document from the rule). It replaces the
  former `StructuralInfoBase.numbered_list_heuristics_enabled`.
- **Trap:** a numbered item that belongs to no list is kept and reported
  (`NumberedListAnnotator`).

## TableRowCutHasEmptyCellAndLowercaseStart

A row of a table was cut by a page break when a cell is empty in the last row of
the page while it holds text in the first row of the next page, and a cell of
that first row starts with a lowercase letter. The declaration of a page
(`table_row_continues`) wins over the rule.

- **Code:** `typo_rules/TableRowCutHasEmptyCellAndLowercaseStart.py`; action site
  `TableExtractor._decide_row_continuation`. Without the rule a row is merged
  only when the page declares it.
- **Trap:** the decision and its reason are reported for each page break of a
  table (warning).

## DiacriticsFoldToBaseLetters

The letters carrying a diacritic that a book uses (the transliteration of a
language, for instance) fold to the closest ASCII base letter.

- **Code:** `typo_rules/DiacriticsFoldToBaseLetters.py`; action site
  `TextExtractor.extract_all` (and the declared names of the chapters,
  `DocumentBreaker`), through `TextSanitizer.sanitize_characters`. The letters
  are those of `StructuralInfoBase.diacritic_foldings` (a book overrides it; the
  default is `DiacriticsFoldToBaseLetters.DEFAULT_FOLDINGS`). Without the rule
  nothing is folded.
- **Trap:** a character that is still not ASCII once folded is reported with its
  page, its code point and its name, and the message says how to fold it: add it
  to `diacritic_foldings` of the structural information (the fix changes the
  output of the book and its references). The output is thus not always plain
  ASCII: the books converted so far keep a few characters (letters of another
  alphabet, an en space, an arrow) that no folding covers.

## SmileyGlyphsFoldToAnEmoticon

The white smiling face and the private-use glyph U+F04A that some PDF fonts use
for a smiley both fold to ":-)". The meaning of U+F04A depends on the font of the
book, hence the declaration.

- **Code:** `typo_rules/SmileyGlyphsFoldToAnEmoticon.py`; action site
  `TextExtractor.extract_all`, through `TextSanitizer.sanitize_characters`.
- **Trap:** none: a glyph that the rule does not know is reported by the trap of
  `DiacriticsFoldToBaseLetters` when the document holds it.

## CaptionIsSetInACaptionFont

The legends of the pictures are set in fonts that the book reserves for them: a
block of lines set entirely in such a font, that is not a box, is a caption. A
caption is cut out of the text of its page and is an object of its own: it is
never merged with a paragraph, never taken for the first or the last paragraph
of a page, and written as a plain paragraph.

- **Declaration:** the style `GeometryDeclaration.CAPTION` of the geometry of the
  book: the base names of the fonts (without the prefix of a font subset), each
  with a size or with `None` for any size, next to the rule in `valid_rules`. A
  book that holds this rule holds `BoxIsATitledBlockInACaptionFont` too, since
  the font alone cannot tell a caption from a box.
- **Boundary:** a line that mixes a caption font and another font is not part of
  a block and stays in the running text.
- **Code:** `typo_rules/CaptionIsSetInACaptionFont.py`; the blocks are found by
  `FontBlockFinder`. The geometry of each page (its spans, with their font and
  size) is read when the page is extracted (`TextExtractor`, with the visitor of
  pypdf, into the `PageGeometryRegistry`), the text itself is left as it is.
  Action site `FontBlockMarker`, called by `LevelBreaker` when the text of a
  page is about to be split into paragraphs, that is once the chapters, the
  sub-chapters and the sections were found in it: it replaces the caption by its
  placeholder. The
  splitter turns the placeholder into a caption part (`CaptionPlaceholder`,
  `ParagraphAndBlockquoteSplitter`), the level breaker into a `CaptionParagraph`,
  which `ParagraphMerger` never takes for the first or the last paragraph of a
  page. Without the rule nothing is cut out.
- **Trap:** a text set in a caption font that no piece of text reads (reported
  with its page once the document is split) and a rule that holds without any
  declared font.

## BoxIsATitledBlockInACaptionFont

A block of lines set in a caption font is a box, not a caption, when a title in
capitals stands right above it, or when it is longer than a caption can be. A
box is a text set apart from the running text of a page (a summary, a list of
steps, a reminder). It stays part of the text: it is the object that a later
rule may drop or condense, and for the time being it is read like any paragraph.

- **Declaration:** the rule in `valid_rules`, with the fonts of
  `CaptionIsSetInACaptionFont`; the class attribute `caption_maximum_lines`
  (9 by default) is the number of lines above which a block is a box.
- **Title above:** the title is the last non-blank line above the block in the
  text being split, or, for a block that opens the text of a level, the name of
  that level (a sub-chapter name was taken out of the text before).
- **Boundary:** only the boxes set entirely in a caption font are found: a box
  that mixes fonts stays plain text. A box shorter than the maximum and
  without a title is taken for a caption, and a caption longer than the maximum
  for a box.
- **Code:** `typo_rules/BoxIsATitledBlockInACaptionFont.py`; action site
  `FontBlockMarker` (see above), which frames the box between two lines
  (`BoxPlaceholder`) instead of cutting it out: the splitter breaks the framed
  text into paragraphs the usual way and marks each one as a paragraph of a box,
  the level breaker makes it a `BoxParagraph` (a paragraph, merged across a page
  break like any other, but never with a paragraph of another kind: a box that
  starts a page does not continue the text above it).
- **Trap:** each box found is reported with its page and what made it a box
  (debug), to be compared with the pages.

## FootnoteReferenceIsSetInASmallerSize

The number that ends the last sentence of a page is a footnote reference, not
part of the sentence, when it is set in a size that the book reserves for such
references. A
reference hides the end of the sentence from the rules that decide whether the
next page continues it ("years,2" does not end with a comma; "costs 3.5" ends
with a digit that belongs to the sentence). The reference stays in the text: the
merge rules are asked about the sentence without it.

- **Declaration:** the rule in `valid_rules`, and the style
  `GeometryDeclaration.FOOTNOTE_REFERENCE` in the geometry of the book
  (`geometry`, `GeometryDeclaration.styles`): a set of (base font name or `None`
  for any font, size) pairs, the size being the effective size (scaled by the
  matrices) in tenths of a point (10.8 points is 108, see `FragmentSize`). The
  geometry layer tags the spans of the style, the rule reads the tag.
- **Boundary:** only the last sentence of a page is looked at, and only when it
  ends with digits that the page holds as a fragment of digits alone, in a
  declared size, right after the text of the sentence (a pull quote or a box may
  end the page after it). The superscript flag and the colour of a span are not
  available from the extractor, and a size alone would take for references the
  small page numbers of a table of contents: a book declares the rule only where
  the sizes are those of its footnotes.
- **Code:** `typo_rules/FootnoteReferenceIsSetInASmallerSize.py`; the spans of
  the page, with their sizes, are read from the `PageGeometryRegistry`; action
  site `ParagraphMerger`, which hands the rules a copy of the last sentence of the
  page without its reference. It replaces the digits that
  `TypoRuleForMerge.TERMINAL_PUNCTUATION` used to accept after the punctuation,
  for every book.
- **Trap:** a rule that holds without any declared size.

## FootnoteMarkIsDropped

The raised marks of the text are the footnote references of the book, and they
are dropped from the text: "mindfulness.3 This is" reads "mindfulness. This is".
The pdf extraction leaves the digit glued to the word ("Abhidhamma1 section"), and
a reference that glues a sentence to the next one makes the tokenizer cut it
elsewhere than the reader does: once the references are gone the numbering of
the sentences of the book may move, so turning the rule on is a decision of the
steward of the book, who updates the reference of the conversion.

- **Declaration:** the rule in `valid_rules`, and the geometry of the book
  (`geometry` and `geometry_overrides` of the structural information, see
  `GeometryDeclaration`): `raised_mark_sizes_in_tenths` and
  `raised_mark_maximum_offset`. That a raised mark is a footnote reference is the
  belief that the rule states; the geometry layer only finds the marks.
  `metrology/geometry_candidate.py` proposes the numbers.
  A book whose references are set in a size that other text shares (The Mind
  Illuminated: 10.8 points, also the size of its sidebars and captions) cannot
  name them by size: a size would turn all that text into marks. It declares
  them by style instead: the style `footnote_reference` (see
  `GeometryDeclaration.styles`), a `raised_mark_minimum_offset` above 0 and the
  `raised_mark_maximum_offset`, and no `raised_mark_sizes_in_tenths`. A mark is
  then a fragment of that style made of digits alone that sits between the two
  offsets above a line; digits of the style at the level of a line, or a word of
  that size, stay in the text. Marks made of a symbol (`*`) are not found that
  way.
- **Boundary:** only the text of the spans that the geometry flags as raised marks
  is dropped, and only on a line whose letters are those of its spans. The
  footnotes at the bottom of the pages are dropped by the `Sanitizer` of the
  book, not by this rule. It does not need the rule
  `FootnoteReferenceIsSetInASmallerSize`, which only tells the merge rules about
  the digits that end a page and keeps them in the text.
- **Record:** each mark dropped is recorded with its label and the letters
  around it (`DroppedFootnoteMark`). Once the document is built, the
  `DroppedFootnoteMarkPlacer` finds each one among the sentences and keeps it in
  `Sentence.dropped_footnote_marks`. With the debug comments on
  (`jejune convert run --with-debug-comments`, or
  `PDF_TO_MARKDOWN_DEBUG_COMMENTS=1`), the markdown tells where the mark stood:
  `<!-- Converter note: footnote 3 dropped -->` right after the word it
  followed. Without them the markdown is unchanged.
- **Code:** `typo_rules/FootnoteMarkIsDropped.py`, of the kind
  `TypoRuleForGeometry`; action site `TextExtractor.extract_all`, once the
  geometry of the page is read and aligned with its text.
- **Trap:** a rule that holds without any declared raised mark size. A dropped
  mark whose surrounding text is no longer in the sentences cannot be placed: it
  is reported as a warning and no comment is written.

## IndentationIsCountedFromTheDeclaredOrigin

The indentation of the lines of a page is counted from the left margin that the
book declares, not from the leftmost text of the page. The layout text counts the
leading whitespaces of a line from the leftmost text of its page: two lines at the
same x are indented differently on two pages when the leftmost text of one of them
is a table that starts further right (The Mind Illuminated, pages 106 and 107:
the list is at x = 89 on both, the body at x = 72, the table at x = 83; the list
is indented by 3 on page 106 and by 1 on page 107).

- **Declaration:** the rule in `valid_rules`, and in the geometry of the pages
  concerned (`geometry_overrides`, or the key `geometry_override` of the page in
  `pages_info`, see `GeometryDeclaration`)
  `indentation_origin_in_points` (the margin, 72) and
  `indentation_space_in_points` (the width of the space with which the layout
  text pads, 6: 17.3 points read as 3 spaces). A page without a declared origin
  is left as it is.
- **Effect:** every line of such a page is padded with the whole number of spaces
  that the distance between its leftmost text and the origin makes, so that the
  regular expressions of the book, written against the indentation of the other
  pages, read it alike. It replaces a `typo_and_fix` that rewrote one space into
  three on that page.
- **Code:** `typo_rules/IndentationIsCountedFromTheDeclaredOrigin.py`, of the kind
  `TypoRuleForGeometry`; action site `TextExtractor.extract_all`.
- **Trap:** a rule that holds without any declared origin.

## FragmentSpaceIsKept

A space that the pdf sets as a fragment of its own is a space of the text:
"I haven't", never "Ihaven't" (page 149 of Mastering the Core Teachings of the
Buddha, the space is a non-breaking one), and "angels floating", never
"angelsfloating" (page 88, a plain space before the ligature "fl"). The layout
mode of pypdf loses it when the pdf gives the same x to the fragments around it
(the text position is not advanced between them): each fragment then looks like
a jump backwards and opens a group of its own, no padding is computed between
the groups, and the fragment holding only the space is dropped as blank. The
words are glued. The ligatures ("fl", "fi") and the initials of the chapters set
the fragments that way.

- **Declaration:** the rule in `valid_rules`. It needs no geometry declaration.
- **Boundary:** `FragmentReader` keeps the fragments that hold a space, plain or
  non-breaking, but those that hold a line break. The rule puts a plain space back
  in the text of a line at each place among its letters that a span holds a space
  at, when the text has no whitespace there, and only on a line whose letters are
  those of its spans. A space at the start or at the end of a line adds nothing,
  and a space that the text already holds is not doubled.
- **Code:** `typo_rules/FragmentSpaceIsKept.py`, of the kind
  `TypoRuleForGeometry`; action site `TextExtractor.extract_all`, once the
  geometry of the page is read and aligned with its text.
- **History:** the rule was introduced as `NonBreakingSpaceIsKept`, for the
  non-breaking space alone.

## TitleEndingAPageIsSetInATitleFont

A line that ends a page is the title of a level (a sub-chapter, a section...)
when it is set in a font and a size that the book reserves for its titles. The
pattern of the titles of a level (its splitter, see `level_splitters` of the
structural information) needs blank lines after the title and a centering that a
long title does not always have in the layout text: a title that ends its page
was glued to the first sentence of the next page by the merge. The sources
of the epigraphs, the attributions of the pull quotes and the titles of the
pictures end pages too and look alike in the layout text; only their font or
their size differs.

- **Declaration:** the rule in `valid_rules`, and the style
  `GeometryDeclaration.TITLE` in the geometry of the book (`geometry`,
  `GeometryDeclaration.styles`): a set of (base name of the font without the
  prefix of a font subset, size) pairs, the size being the effective size in
  tenths of a point (16.6 points is 166, see `FragmentSize`). The geometry layer
  tags the spans of the style, the rule reads the tag.
- **Boundary:** only the last text of a page is looked at, and only when the
  last fragment of the page reads, letter for letter, as the last line of the
  text. A title in the middle of a page is left to the pattern of the book.
- **Code:** `typo_rules/TitleEndingAPageIsSetInATitleFont.py`; the spans of
  the page, with their fonts and sizes, are read from the `PageGeometryRegistry`;
  action site `FontBlockMarker.mark_ending_title`, called by `LevelBreaker`
  before the text is split into the sublevels of a level, which replaces the line
  by its placeholder (`TitlePlaceholder`). The splitter of the level that the title
  names reads the placeholder as it reads a name (the splitter of the book
  decides which level that is: the placeholder is left alone by the splitters of
  the other levels). The pattern of the book is not involved: it still decides
  what a title in the middle of a page is.
- **Trap:** a rule that holds without any declared title font.

## IllustrationRepeatingBodyIsDropped

A page whose whole text repeats the text of other pages is an illustration
decorated with a quote of the body: it is dropped, without loss of content. The
rule removes text from the document.

- **Declaration:** the rule in `valid_rules`. The book flags nothing: the pages
  that it flags with `drop_page` (covers, tables of contents, blank pages...) are
  dropped without any test, and are not the subject of the rule.
- **How a page is found:** the letters and digits of its text (a hyphen, a line
  break or a space do not count) are checked by stretches of 30 letters: all of
  them must be found in the other pages that do not repeat anything themselves.
  A text shorter than 30 letters is never a quote.
- **Boundary:** an illustration whose text is its own (a caption, a list) is
  kept, and so is a page that only partly repeats the body. A page repeating
  only pages that are dropped themselves is kept.
- **Code:** `typo_rules/IllustrationRepeatingBodyIsDropped.py`; action site
  `TextExtractor.extract_all`, which asks the rule once the text of every page is
  extracted, drops the pages found from the text, and has the structural
  information drop them (`StructuralInfoBase.drop_page_repeating_the_body`):
  `DocumentBreaker` then skips them like a page flagged with `drop_page`.
- **Note:** a dropped page has no element in the document, so it leaves a
  converter note in the markdown, at the place where the page was, in place of
  its page marker: `<!-- Converter note: redundant illustration removed, page
  reader=122 pdf=139 -->`. It is written with the page markers (debug
  comments), nothing otherwise. The structural information keeps the pages dropped
  (`pages_dropped_by_rules`), `DocumentBuilder` hands them to the
  `PagePlacer`, which puts a page comment with a note (`PageComment.note`)
  before the first element on a later page, inside a paragraph when the
  paragraph goes on after the page.
- **Trap:** a page whose text is half repeated or more but not dropped is
  reported with its page and the share found. Each dropped page is reported
  (debug), and by its note in the markdown.

## RunningHeaderIsRemovedByPattern

The running header printed at the top of each page (the title of the book or of
the chapter, the page number...) is no text of the page: it is removed. A page
that opens a chapter has no header: the chapter name was taken out of its text.

- **Declaration:** the rule in `valid_rules`, and the method `get_page_header`
  of the structural information, which gives the header of a page as a regular
  expression (an empty pattern: the page has no header; the default for every
  page).
- **Boundary:** the header is looked for at the very beginning of the page text
  and nowhere else: an unanchored removal would also strip every "x" of the body
  when the header is the page number "x". The whitespace that follows it is
  removed with it. A footer, or a tag that is on some pages only, is no header:
  it is left to the sanitizer of the book.
- **Code:** `typo_rules/RunningHeaderIsRemovedByPattern.py`; action site
  `DocumentBreaker.break_document_into_chapters`, which asks the rule for each
  page that does not open a chapter, right before the sanitizer of the book.
  Without the rule no header is removed.
- **Record:** each header removed leaves a note on its page when the debug
  comments are on, right after the page marker:
  `<!-- Converter note: running header dropped: '287 THE VIPASSANA JHANAS', page
  reader=287 pdf=288 -->` (see `PageNote`, `ConverterNote`).
- **Trap:** a header that is not found at the beginning of the page text stops
  the conversion (`ConverterError`), naming the page, the pattern and the
  beginning of the text.

## IlluminatedLettering

A page that opens with an illumination (a decorated first letter, set larger
than the text and spreading over two lines, also called a drop capital) confuses
the extraction of the text: the letter ends up away from the first word of the
paragraph. The rule puts it back before the first word. Illuminations are rare,
hence the rule is opt-in, page by page.

- **Declaration:** the rule in `valid_rules`, and in `pages_info` the key
  `illumination: True` of each page that opens with an illumination. The page is
  not necessarily one that opens a chapter of the top level of the document (the
  chapters of a book may be a lower level). Two ways to find the letter:
  - the optional key `illumination_delimiter` of the page: the letter followed
    by the text that stands after it in the extracted text (e.g. `"Wwords"`),
    for a letter that ends up mid-text, after a return character. The key is
    refused without `illumination`.
  - without delimiter, the pattern: a title, blank lines, then a first line of
    text that misses its first letter (it starts with a lowercase letter) while
    the letter is the first character of the second line.
- **Boundary:** only the pages that declare it are repaired, the rule never
  detects an illumination. A letter that is a word on its own (`I`, `A`) is
  separated from the word that follows it. With a delimiter, the hand made
  spacing of the first lines of a page that opens a chapter of the top level is
  removed too.
- **Code:** `typo_rules/IlluminatedLettering.py`; action site
  `DocumentBreaker._treat_page_text`, which asks the rule for each page that
  declares an illumination, right before the sanitizer of the book. Without the
  rule nothing is repaired, and a page that declares an illumination is reported
  (a warning of the logger `pdf_to_markdown`).
- **Trap:** a page that declares an illumination where nothing is found to
  repair stops the conversion (`ConverterError`), naming the page: a delimiter
  that is not found, or found more than once; a text that is not a title
  followed by blank lines and two lines; a first line that does not start with a
  lowercase letter.

## KeyPointIsAPullQuote

A "key point" box, set apart on a page (a title, then a few lines), is written
in the layout of a pull quote. Otherwise its title would be taken for a chapter
name (all capitals) and each of its lines for a paragraph. The title becomes the
first line of the pull quote, emphasized (which also keeps it from being taken
for a chapter name), a title wrapped on a second line being glued back together;
the lines of the body keep one line each.

- **Declaration:** the rule in `valid_rules`, and two regular expressions in the
  class attributes `key_point_pattern` and `key_point_title_pattern` of the
  structural information, applied on the layout text of a page line by line. The
  first describes the whole box and has three groups (the title, the second line
  of the title if any, the lines of the body); the second describes the title
  line alone.
- **Code:** `typo_rules/KeyPointIsAPullQuote.py`; action site
  `DocumentBreaker.break_document_into_chapters`, right before the sanitizer of
  the book. A document that holds the rule without declaring the patterns is
  refused.
- **Trap:** a title line that no box includes (its body is missing, or does not
  match) is reported with its page; its text stays as the page printed it.

## VerseLineEndsAreKept

A line end inside a paragraph is a line end of the text: the four lines of a stanza
(a poem, an address...) are written one per line, instead of being folded into a
single line as the lines of running text are. The sentences do not change: the
words of a sentence are those of the folded text, only the places where the
printed text went to the next line are remembered.

- **Declaration:** the rule in `valid_rules`. Nothing else: every paragraph of the
  book is concerned, so a book that mixes verse and prose does not hold it.
- **Boundary:** only the paragraphs (not the blockquotes, the boxes, the captions
  nor the tables), and only the newlines that the paragraph splitter of the book
  leaves inside a paragraph. A newline between two sentences is a line end after
  the last word of the first one. A line is written with a markdown hard break
  (two trailing spaces, exactly: `markdownlint` MD009 accepts it with its default
  `br_spaces` of 2); the last line of a paragraph, and the line before a page
  marker, end without it. The lines that follow the first one stand at the column
  where the text of an item of a list starts. A paragraph that has line ends is
  never wrapped to a maximum line length.
- **Code:** `typo_rules/VerseLineEndsAreKept.py`; action sites
  `DocumentBuilder.break_paragraph_into_sentences` (the line ends are kept in
  `Sentence.line_end_after_words`, found by
  `SentenceBreaker.break_into_sentences_with_line_ends`) and
  `MarkdownWriter.paragraph_lines` (`_verse_lines`). Without the rule nothing is
  kept and the output is the one of before the rule existed.
- **Trap:** the number of line ends of each paragraph written is reported
  (debug).

## Rules that a book brings

A convention that only one book has (the folding of its bullets, for example)
needs no place in this package. The book defines the
rule as a class that derives from `TypoRule` in its own repository, and lists an
instance in the class attribute `book_rules` of its structural information.

- **Registered** with the rules of the package, so that `valid_rules` and
  `rejected_rules` name it the same way, and `rule_if_holds` hands it over. A
  rule of a book that takes the name of another rule is refused.
- **Acted on** by the code of the book (its sanitizer, for example), which asks
  `structural_info.rule_if_holds(<slug>)`: the guard test of the package only
  concerns the rules of the package.
- **Documented** in the repository of the book, with the same entry as the rules
  of this file (statement, declaration, boundary, code, trap).

## Which book declares which rule

Each book declares its rules in the structural information it derives from
`StructuralInfoBase`. This package does not know which books use it.
