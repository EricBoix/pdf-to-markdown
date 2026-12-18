# Layout text versus visitor geometry

Reading order of this document: the problem, the vocabulary, the two views,
the two operations (grouping, then matching), what goes wrong, and finally the
measurement tool that counts what goes wrong.

## 1. The problem

The converter reads a PDF page as a string of text, and rebuilds the geometry
of the page (indentation, fonts) from that string with heuristics. Those
heuristics cause most of the workarounds of the package and of the book
converters.

pypdf can also give the real geometry, but not in the same extraction as the
text that we trust. So we have two descriptions of the same page, and we want
to attach the geometry of the second to the lines of the first. That needs two
operations, **grouping** and **matching**, defined below. This directory holds
the tool that measures how well they work, and the drawings that explain them.

## 2. Vocabulary

Read the terms in this order: each one uses the terms above it.

- **View**: one description of a page, produced by one pypdf extraction. There
  are two views of every page, and they come from two separate pipelines of
  pypdf.
- **Layout view**: the view of `extract_text(extraction_mode="layout")`. It is
  one string.
  - **Layout line**: a non-empty line of that string. It is the text we trust:
    sentences, `typo_and_fix` and the catalog references are built on it.
  - **Padding**, or **x_int**: the number of spaces at the start of a layout
    line. It is an integer, and it is the x of the line on a character grid,
    counted in spaces from the leftmost text of the page, not from the page
    edge.
- **Visitor view**: the view of `extract_text(visitor_text=...)`. It is a list
  of fragments.
  - **Fragment**: a piece of text with its matrices: x_pt and y in points,
    size, font. Roughly one line, cut at a font change.
  - **x_pt**: the x of a fragment, a real number in points (1 pt = 1/72 inch),
    from the left edge of the page, margin included.
  - **Baseline**: the y of the bottom of the letters of a fragment.
- **Two units of x**: x_int belongs to the layout view and x_pt to the visitor
  view. They are never compared directly: the same x_pt gets a different x_int
  on two pages, because x_int counts from the leftmost text of each page. They
  are related only by a fit made on one page (section 4.2).
- **Grouping**: building lines out of the fragments of the visitor view. It
  works inside one view, and it is geometric: it uses the y of the fragments.
  - **Geometry line**: the result of grouping. Fragments whose baselines are
    close are put in one line, sorted by x_pt.
  - **Tolerance**: how close two baselines must be to be in the same line.
    In the tool, a fixed 3 points (stage S0) or a fraction of the font size
    (stage S1). Proposed: a whole number of points that the book declares
    (section 4.3).
  - **Body text**: the fragments that are neither a raised mark nor an initial.
    The proposal builds the lines from them alone.
  - **Raised mark**: a small printed symbol, set raised after a word: the digit
    of a footnote reference (`mindfulness.3`), or a symbol such as `*` or `†`.
    It belongs to the line of the word, but its baseline is higher than the
    tolerance allows, so grouping makes it a line of its own. A PDF can set it
    in four ways. In the two books where it was checked (MCTB2 and The Mind
    Illuminated) it is the first: the same font as the text, at a smaller size
    (5.8 pt against 10), shifted up (3.3 pt). The visitor gives its size and
    its baseline, not a text rise.
    1. A smaller size in the same font, on a higher baseline.
    2. A font made for superscripts, or a substituted glyph: the font name or
       the glyph differs.
    3. A Unicode superscript character (`¹`, `²`, `³`) in the text.
    4. A text rise with an unchanged size (how the visitor reports it is not
       checked).

    A size alone does not prove a mark: digits of size 8 in MCTB2 (pages 300
    to 399) and the source references at the end of The Mind Illuminated (size
    12) are not footnote references. A book declares the sizes and the offset
    of its marks (section 4.3). The footnote labels at the bottom of a page are
    raised too (4.7 pt on MCTB2 page 61).
  - **Offset**: how far above the baseline of a line a fragment sits, in
    points.
  - **Initial**: a large first letter of a chapter, set on two lines (a drop
    cap, an illumination): 28.6 pt on MCTB2 against 10 for the text. Its
    baseline is that of the second line.
- **Matching**: finding, for each layout line, the geometry line that is the
  same line of the page. It works across the two views, and it is textual: it
  compares the content of the lines. A layout line and a geometry line that are
  matched give the layout line its x_pt, font and size.
  - **Key**: the text of a line with all its whitespace removed. Two lines are
    equal when their keys are equal. Whitespace is removed because the two
    views disagree about spaces.
  - **Tie**: a layout line with several equal geometry lines left. Something
    must choose one: the order, or x_int checked against x_pt.
  - **Merge**: an unmatched layout line whose key equals the concatenation of
    two or three unmatched geometry lines (a heading on another baseline).
- **Page number**: in this directory, always the 0-based index of the page in
  the PDF file, as pypdf counts it. It is neither the page number of a PDF
  viewer (which starts at 1) nor the number printed in the book.
- **Aligned page**: a page where every layout line is matched and every
  geometry line is used. The tool counts these.
- **Fallback**: what a layout line gets when it has no match: no geometry, only
  the text. Two policies, which the tool counts both:
  - **Page-level fallback**: a page that is not aligned gets no geometry at
    all.
  - **Line-level fallback**: only the unmatched lines have no geometry, and the
    matched lines of the same page keep theirs.

In one sentence: grouping makes the lines of the visitor view, and matching
pairs them with the lines of the layout view. A failure of grouping shows up as
a failure of matching, because the two sets of lines are then cut differently.

## 3. The two views

![The same page, read by pypdf in two ways](two_views.svg)

The layout view has the text and no coordinates. The visitor view has the
coordinates, and not the same spaces.

Each view has its own x, in its own unit. The next two drawings show the same
two consecutive pages, one above the other, each seen through one view only.

![x_pt, the x of the visitor view](x_pt_visitor_view.svg)

In the visitor view, the list is at the same x_pt on both pages.

![x_int, the x of the layout view](x_int_layout_view.svg)

In the layout view, the same list gets a different x_int on each page, because
x_int counts from the leftmost text of the page, and that moves.

The next drawing compares the two views as boxes placed on a page: one box per
layout line on the left, one box per fragment on the right, row by row.

![The two views as boxes on a page](views_as_boxes.svg)

### Where x_pt comes from

![What pypdf knows about the position of a fragment](pypdf_positions.svg)

The position of a fragment is the translation of the combined matrix. The
right edge is not given.

## 4. Grouping and matching operations

Two operations attach the geometry of the visitor view to the lines of the
layout view: grouping first, then matching. The drawing below draws both on the
same six rows as the last drawing of section 3. Grouping is a thick outline
inside the visitor view: the fragments whose baselines fall in the same strip
become one geometry line. Matching is an arrow between the two views: green
when a layout line and a geometry line have the same key, dashed after a merge,
red when the keys differ.

![Grouping and matching, on the same boxes](grouping_and_matching_as_boxes.svg)

Row D shows why the two operations are linked: the footnote marker falls
outside the strip, grouping makes it a line of its own, and the layout line
(which keeps the marker) then finds no match.

The next two sub-sections define each operation step by step.

### 4.1 First operation: grouping

Input: the fragments of the visitor view of one page. Output: geometry lines.

1. Drop the junk: empty fragments, `'\n'` fragments, fragments outside the
   page, rotated fragments (layout mode strips rotated text too).
2. Sort the fragments by y, from the top of the page, then by x_pt.
3. Walk the fragments. A fragment joins the current line when its baseline is
   within the tolerance of the line, else it starts a new line.
4. Sort each line by x_pt, join its text, and compute its key.

The tolerance is the delicate choice. A footnote marker sits above the
baseline: with a tolerance that is too small it becomes a line of its own. A
tolerance that is too large merges lines that are really two.

### 4.2 Second operation: matching

Input: the layout lines and the geometry lines of one page. Output: pairs.

1. **In order.** Match the keys with a longest common subsequence
   (`difflib.SequenceMatcher`). Equal keys in the same order are matched.
2. **Out of order.** A layout line still unmatched takes an equal geometry
   line anywhere on the page. If several are equal, it is a tie: the first in
   order, or the one whose x_pt best fits `intercept + slope * x_int`, a line
   fitted on the page from the pairs of step 1.
3. **Merge.** A layout line still unmatched takes two or three geometry lines
   whose keys, sorted by x_pt and concatenated, equal its key.
4. **Result.** Matched layout lines receive the geometry. Unmatched layout
   lines stay without geometry (line-level fallback): they are the failures
   that are counted.

Matching never changes the text. It only attaches geometry to the lines of the
layout view (the "annotate-only" choice of the plan).

### 4.3 The numbers a book declares (proposed)

The tolerance of 4.1 is one of four whole numbers that a book declares (and a
fifth field, `styles`, below), so
that grouping acts on units that a person checked on the pdf and never on a
threshold computed from the page (see `design_exact_geometry.md` of
`pdf-to-markdown`). The names are proposed: the package does not read them yet,
and `align_measure.py` still uses the fixed tolerance of the stage S0.

![The four numbers of a geometry declaration](geometry_declaration.svg)

The fifth field, `styles`, names sets of (font, size) pairs: the title of the
sections, the footnote references. The geometry layer tags each span with the
names of the styles it matches and gives the tag no meaning, the rules do (the
rule `TitleEndingAPageIsSetInATitleFont` reads `title`,
`FootnoteReferenceIsSetInASmallerSize` reads `footnote_reference`). A style does
not change the grouping, and a book declares its styles in its geometry, never
as an attribute of its own.

Grouping uses them in two steps. The fragments whose size is neither a raised
mark size nor an initial size build the lines, with the baseline tolerance.
Then each raised mark and each initial is attached to the nearest line that its
number allows, and flagged. The numbers are those of an experiment on the four
books (`measures_result.md` does not hold it): with them 603 of the 608 pages
of MCTB2 align, instead of 536 with the fixed tolerance alone.

## 5. What goes wrong

![Matching a layout line with its geometry line](alignment_problem.svg)

Four cases, from the easiest:

1. Same content: the two lines are cut the same way and match.
2. A baseline offset splits a line (footnote marker): a grouping failure, and
   so a matching failure.
3. A run-in heading on another baseline: the line is split in two, and a merge
   repairs it.
4. Table cells on several baselines: not understood yet, some pages match
   after a merge and some do not.

## 6. The measurement tool

`align_measure.py` runs grouping and matching on every page of PDF files and
counts the pages that are aligned. It reads the PDF files, changes nothing, and
writes a JSON report on its standard output. The tool lives in `metrology/`
with the other measuring tools (see `metrology/README.md`); this section
describes how to run it.

### Prerequisites

- Run from the root of this repository, with the project environment
  (`uv run`), which provides pypdf.
- The PDF files to measure. The catalog books keep theirs in
  `original_data/` of their own repository, next to this one, for example
  `../jejune_doc_The_Mind_Illuminated/original_data/`.
- The tool uses `pypdf._text_extraction.mult`, a private function of pypdf.
  The results were obtained with pypdf 7.1.0 (the locked version).

### Usage

```bash
uv run python metrology/align_measure.py \
  PDF_FILE_OR_BOOK_REPOSITORY [...] > result.json
```

Each argument is a pdf file or the clone of a book repository (see
`metrology/README.md`), and names its book in the report: the name of the
repository, or of the pdf file without its extension. Example, for one book:

```bash
uv run python metrology/align_measure.py \
  ../jejune_doc_The_Mind_Illuminated > result.json
```

- Page errors go to the standard error.
- Redirect the output outside the repository (a scratchpad directory) unless
  the result is meant to be kept.
- Duration: about one minute per 500 pages, since every page is extracted
  twice.

### Stages

The tool measures five cumulative stages. A stage is a choice of grouping
(S0, S1) or one more step of matching (S2 to S4).

- S0: grouping with a fixed tolerance of 3 points. Matching in order only.
- S1: grouping with a tolerance of 0.5 times the font size. Matching in order
  only.
- S2: S1, then matching out of order (section 4.2, step 2), first come on ties.
- S3: S2, with the ties resolved by x_int against x_pt.
- S4: S3, then the merges (section 4.2, step 3).

### Reading the report

For each book:

- `pages`, `layout_lines`: the size of the book.
- `aligned_pages`, `matched_layout_lines`: the counts per stage.
  `matched_layout_lines` is the coverage under the line-level fallback.
- `layout_lines_on_aligned_pages`: the layout lines on aligned pages, per
  stage. It is the coverage under the page-level fallback.
- `unmatched_layout_lines_S4_examples`: the first unmatched layout lines at
  stage S4, with their page, to see what kind of line fails.
- `failing_pages_S1`, `failing_pages_S4`: the pages that are not aligned, with
  0-based page indexes (the reader page, not the printed number).
- `first_words_of_failing_pages_S1`: for each page that fails at S1, the first
  words of its first non-empty layout line, to recognise the page.
- `ties`: layout lines that had a tie.
  `ties_where_padding_changes_choice` counts those where S3 chooses another
  line than S2; `tie_examples` lists the first of them.
- `median_fit_residual_points`: the median, over the pages, of the distance
  in points between the x_pt of a line and the x_pt predicted from its x_int.
  A small value means x_int is a good proxy of x_pt.

### Writing measures_result.md

`measures_result.md` is generated from the JSON report, in two steps. The
report of the last run is kept next to it, in `measures_result.json`.

1. Run the tool (section "Usage") and keep its JSON output.
2. Run the generator on that report:

```bash
uv run python metrology/make_measures_result.py \
  report.json --output docs/Layout_vs_position/measures_result.md \
  --observations docs/Layout_vs_position/measures_observations.md \
  --code-commit COMMIT --book-commit NAME=COMMIT [--book-commit ...] \
  [--date YYYY-MM-DD] [--pypdf-version X] [--note "free line"]
```

- Every number and list comes from the report: the tables, the failing pages
  with their first words, the unmatched lines, the padding and the coverage.
- The conditions are arguments, because the report does not hold them: the
  commit of this repository (`--code-commit`, required), the commit of each
  book repository (`--book-commit NAME=COMMIT`, with the names that the
  tool gave to the books in the report), the date (default: today), the pypdf
  version (default: the installed one) and free lines (`--note`).
- The observations are conclusions, so they are written by hand in
  `measures_observations.md`, which the generator appends. Update that file
  after a new run, since its numbers are not checked against the report.
- Without `--output` the Markdown goes to the standard output.
- The generator imports `align_measure.py` from its own directory, for the
  stage constants.

### Proposing a geometry declaration

`geometry_candidate.py` helps a doc-steward to find the numbers of section 4.3.
The tool lives in `metrology/` with the other measuring tools (see
`metrology/README.md`); this section describes its report. It reads the pdf
with the geometry layer of the package (it imports `pdf_to_markdown`, so it
runs from the root of this repository) and prints Markdown:

```bash
uv run python metrology/geometry_candidate.py \
  PDF_FILE_OR_BOOK_REPOSITORY [...] [--every N] [--tolerance POINTS]
```

- **Sizes**: every effective size in tenths of a point, with its spans and its
  characters, the fonts it is set in and, for a size other than the body, the
  first spans set in it (page and text), to tell what the size names (a title, a
  legend, a mark...). The body is the size that most characters are set in. A
  size whose tenths lie within 0.1 of a rounding boundary is flagged.
- **Candidates for the raised marks**: the short digits and symbols smaller than
  the body that stand above the baseline of a line, by size, with the offsets
  seen and the share of the spans of that size that they make.
- **Candidates for the initials**: the single letters at least twice the body.
- **Candidates for the styles**, by kind, each with its spans and its first
  examples, then the `styles` they would make:
  - `title`: a (font, size) larger than the body, whose spans are mostly alone on
    their line;
  - `footnote_reference`: a size smaller than the body whose spans are mostly
    digits only (the font is left open, as `(None, size)`);
  - `caption`: a font that is no body font, set mostly below the body size and in
    whole lines (its sizes are left open);
  - `lead_word`: a (font, size) whose spans mostly start a line as one to three
    words followed by another font.

  They are weaker than the numbers above. On The Mind Illuminated, against the
  styles its steward declared: the footnote reference size 108 is found exactly,
  `MinionPro-It` at 166 is among six title candidates (the others are the other
  titles of the book), `MinionPro-Bold` is found as a lead word at 144 (declared
  in any size), one of the four caption fonts is found (`CronosPro-LtCapt`; the
  others set few lines, or mix fonts on a line) and `MinionPro-BoldIt` is missed.
  Zen and Four Hundred Stanzas get title candidates or none, no more. A candidate
  tells where to look: the steward checks the pages and names the styles.
- **The candidate declaration**, as the Python text of a `GeometryDeclaration`.
  A size is proposed only when at least half of its spans are candidates: the
  references of The Mind Illuminated are set in a size that other text shares, so
  none is proposed there.
- **Margins**: the spans joined at exactly the tolerance, those left out just
  beyond it, the marks at exactly the maximum offset or just beyond it, with the
  pages. A decision that lies on a declared number is what changes with a
  producer or a version of pypdf.
- **Short last lines** (with `--short-last-lines COLUMNS`): the pages whose last
  line ends at least that many columns of the layout text before the longest
  line of the page. They are candidates for the flag `paragraph_fits_on_page`,
  which stays a belief of the steward: on the three books that declare it, the
  declared pages end on a short line more often than the others (a median of 48
  to 71 columns before the longest line, against 13 to 35), but the two groups
  overlap, so the flag is not inferred.

The tool proposes, the steward asserts: every value is checked on the pages
before it is declared (it also lists the 24 point single letters of MCTB2 as
initials, which the declaration written by hand does not hold: they may be
capitals of another kind). The tool computes decimals and statistics freely: it
is not the converter. With the candidates it prints, the four books align as with
the hand written declarations (MCTB2 604 of 608 pages, the others all).

### Counting the characters of a book

`character_census.py` helps a doc-steward to decide the rules that act on
characters, and the rules that a book may bring. The tool lives in
`metrology/` (see `metrology/README.md`); this section describes its report. It
imports nothing from `pdf_to_markdown`, and prints Markdown:

```bash
uv run python metrology/character_census.py \
  PDF_FILE_OR_BOOK_REPOSITORY [...] [--every N]
```

- **Characters that are not ASCII**, by kind (letter with a diacritic, private
  use glyph, typographic character, symbol, other), with the code point, the
  name, the count, the pages and examples: evidence for
  `DiacriticsFoldToBaseLetters` and `SmileyGlyphsFoldToAnEmoticon`. The
  typographic quotes, dashes and ellipses are folded for every book (see
  `rules_implicit.md`).
- **Non-breaking spaces** in the fragments of the visitor: evidence for
  `FragmentSpaceIsKept`.
- **Spaced ellipses** (". . ."): evidence for `SpacedEllipsisIsAnEllipsis`.
- **Lines cut with a hyphen** before a line that starts in lowercase, and **lines
  that start with a bullet**: evidence for the rules that a book brings (the
  repair of hyphenated words, the folding of bullets).

A count of 0 is not evidence against a rule: the book has no object for it.

### Reading the edges of the pages

`page_edges.py` helps a doc-steward to decide the rules about the headers, the
page numbers and the chapter openings. The tool lives in `metrology/` (see
`metrology/README.md`); this section describes its report. It reads the pages
with the layout text and the geometry layer of the package (it imports
`pdf_to_markdown`, so it runs from the root of this repository), and prints
Markdown:

```bash
uv run python metrology/page_edges.py PDF_FILE_OR_BOOK_REPOSITORY [...]
```

- **Lines that repeat at an edge** (the two first and the two last lines of the
  pages, digits masked): the running headers and footers. A header is the object
  of `RunningHeaderIsRemovedByPattern`, a footer is left to the sanitizer of the
  book.
- **Page numbers at the edges**: the lines made of digits alone, and the
  difference between the number printed and the 0-based index of the page
  (`convert_to_logical_page_number`).
- **Pages that hold little text**: candidates for `drop_page` and for
  `IllustrationRepeatingBodyIsDropped`.
- **Pages that hold rotated text**: the chart and figure pages (the title of
  an axis, a margin note), with the rotated pieces of text found. The converter
  drops the rotated text itself (see `FragmentReader`); the page is a candidate
  for `drop_page`, which the steward decides after looking at it. In MCTB2 the
  five pages 310 to 314 hold some, and no other page does.
- **Pages that open like a chapter**: a short first line without any lowercase
  letter, with its centering (the pattern of the chapter splitter).
- **Origin of the indentation**: the leftmost x of the text of each page in points
  against the leading whitespace of its leftmost layout line, evidence for
  `IndentationIsCountedFromTheDeclaredOrigin`.

### Limits

- The tolerances (`FIXED_TOLERANCE`, `SIZE_TOLERANCE_FACTOR`) are class
  attributes of `AlignmentMeasure`. The size-tied value was not tuned.
- Aligned means same content, ignoring whitespace: it does not check that the
  matched lines are the right ones when two lines hold the same text.
- Reading order is not measured, only whether a match exists.
- The tool does not keep the geometry: it is a measurement, not the
  implementation of the geometry intermediate representation.
- The fragments are grouped first and compared afterwards. Matching each
  fragment directly against the layout text, without grouping, is an idea that
  is not implemented.

## 7. Manual results

Facts recorded by hand, which the tool does not measure. Each one names its
source and its status.

### The Mind Illuminated: the failing pages hold tables

- **Statement**: every page of The Mind Illuminated that does not align holds
  a table. The pages are 32, 73, 97, 98, 107, 108, 449, 450, 451 and 492
  (0-based indexes, the list of `measures_result.md` at stage S1).
- **Source**: the user, 2026-12-14, from reading the pages. It is not measured
  by the tool, and I have not checked it page by page.
- **Direction**: the statement goes one way. Every failing page has a table;
  that every page with a table fails was not checked.
- **Consequence**: the failures of this book are table failures. The merges
  (stage S4) repair 8 of the 10 pages, and pages 449 and 450 still fail. An
  earlier reading attributed some of these pages to run-in headings in small
  capitals (page 32, for one). Both may be true on one page, and it should be
  revisited, as should case 3 of section 5.

## 8. Files

- `README.md`: this document.
- `align_measure.py`: moved to `metrology/` (see `metrology/README.md`), the
  measurement tool.
- `make_measures_result.py`: moved to `metrology/`, the generator of
  `measures_result.md` from the JSON report.
- `measures_result.json`: the JSON report of the last run of the tool.
- `measures_observations.md`: the hand-written observations, appended to
  `measures_result.md` by the generator.
- `measures_result.md`: the result of one execution, with the commits and
  versions it was obtained on. Generated: do not edit it by hand.
- `two_views.svg`: the layout view against the visitor view.
- `alignment_problem.svg`: the four cases of matching.
- `views_as_boxes.svg`: the two views compared as boxes placed on a page.
- `grouping_and_matching_as_boxes.svg`: the same boxes, with grouping (outlines
  in the visitor view) and matching (arrows between the views).
- `x_pt_visitor_view.svg`: x_pt, the x of the visitor view, on two pages.
- `x_int_layout_view.svg`: x_int, the x of the layout view, on the same pages.
- `pypdf_positions.svg`: the position (x_pt) of a fragment.
- `geometry_candidate.py`: moved to `metrology/` (see `metrology/README.md`),
  proposes a geometry declaration and reports its margins.
- `geometry_declaration.svg`: the four numbers of a geometry declaration.
- `character_census.py`: moved to `metrology/` (see `metrology/README.md`),
  counts the characters that are not ASCII, the non-breaking spaces, the spaced
  ellipses, the hyphenated line ends and the bullets of a book.
- `page_edges.py`: moved to `metrology/` (see `metrology/README.md`), reports the
  headers, the footers, the page numbers, the chapter openings and the origin of
  the indentation of a book.
