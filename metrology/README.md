# Metrology

Tools that measure a pdf (and what the converter does with it) **before** the
`Convert/` code of a book is written or changed: they help a doc-steward to find
the rules to declare and the numbers of the geometry declaration.

They are outside the package, like the other evaluation tools of `docs/`: the
converter compares whole numbers that the steward declares (see
`docs/design_exact_geometry.md`), and these tools may compute decimals, counts
and statistics freely. What they print is a candidate or an observation, never a
decision: the steward looks at the pages, then declares.

Nothing here writes to a book repository.

## Running a tool

Run from the root of this repository, so that `pdf_to_markdown` is importable
(the environment of the package, `uv sync --extra dev`):

```bash
uv run python metrology/<tool>.py ...
```

Do not run a tool with `-I`: they import sibling modules (`pdf_source.py`, for
the arguments), which `-I` removes from the import path by removing the folder
of the script.

## The arguments

Every tool takes, as positional arguments, one or several of:

- **A pdf file**, as it is:
  `uv run python metrology/font_pairs.py ../jejune_doc_X/original_data/book.pdf`.
- **The clone of a book repository**, `jejune_doc_X`: the tool reads its
  `manifest.yaml`, takes the entry `pdf_file` (the path of the pdf, relative to
  the repository) and measures that pdf.
  `uv run python metrology/font_pairs.py ../jejune_doc_X`.

The report of a book is titled with the name of its repository, or with the
name of the pdf file without its extension. A repository whose manifest has no
`pdf_file` (a book whose original form is not a pdf: Four Noble Truths, Rob
Burbea) is refused with that message. The options (`--every`, `--tolerance`...)
come before or after the positional arguments.

The manifest is read for its `pdf_file` line only (the package has no yaml
dependency): keep that entry on one line of its own, at the start of the line.

`line_order.py` and `geometry_overrides.py`, which read the converter of the
book, accept one repository only.

## The tools

### `geometry_candidate.py`: a geometry declaration for a pdf

Proposes the sizes, the raised marks, the initials, the named styles and the
tolerance of a `GeometryDeclaration`, and reports the margins of the proposal.
Reads the pdf only.

```bash
uv run python metrology/geometry_candidate.py \
  PDF_FILE_OR_BOOK_REPOSITORY [...] [--every N] [--tolerance POINTS]
```

The options and the sections of its report are described in
`docs/Layout_vs_position/README.md`, section "Proposing a geometry
declaration".

### `character_census.py`: the characters of a book

Counts the characters that are not ASCII, the non-breaking spaces, the spaced
ellipses, the hyphenated line ends and the bullets, to decide the rules that act
on characters. Reads the pdf only, and imports nothing from `pdf_to_markdown`.

```bash
uv run python metrology/character_census.py \
  PDF_FILE_OR_BOOK_REPOSITORY [...] [--every N]
```

The report is described in `docs/Layout_vs_position/README.md`, section
"Counting the characters of a book".

### `page_edges.py`: the edges of the pages

Reports the running headers, the footers, the page numbers, the pages that hold
little text or rotated text (candidates for `drop_page`), the chapter openings
and the origin of the indentation of a book, to decide the rules about them.
Reads the pdf with the layout text and the geometry layer of the package.

```bash
uv run python metrology/page_edges.py PDF_FILE_OR_BOOK_REPOSITORY [...]
```

The report is described in `docs/Layout_vs_position/README.md`, section "Reading
the edges of the pages".

### `align_measure.py`: do grouping and matching align the pages?

Runs grouping and matching on every page of the pdf and counts the pages that
are aligned, stage by stage. Reads the pdf only (and the private function
`pypdf._text_extraction.mult`), and writes a JSON report on its standard output.

```bash
uv run python metrology/align_measure.py \
  PDF_FILE_OR_BOOK_REPOSITORY [...] > result.json
```

Its stages, its prerequisites and the meaning of the report are described in
`docs/Layout_vs_position/README.md`, section "The measurement tool".

### `make_measures_result.py`: the report of `align_measure.py` as Markdown

Writes `docs/Layout_vs_position/measures_result.md` from the JSON report of the
previous tool, with the conditions of the run (commits, date, pypdf version) as
arguments. It imports `align_measure.py` for the stage constants.

```bash
uv run python metrology/make_measures_result.py report.json \
  --output docs/Layout_vs_position/measures_result.md \
  --observations docs/Layout_vs_position/measures_observations.md \
  --code-commit COMMIT --book-commit NAME=COMMIT
```

The other arguments and the way to write the observations are described in
`docs/Layout_vs_position/README.md`, section "Writing measures_result.md".

### `geometry_overrides.py`: what a book declares for its geometry

Lists the geometry that a book declares (the fields that differ from the
defaults), its `geometry_overrides` and the `geometry_override` of its pages in
`pages_info`: which books depend on a geometry of their own on some pages, and
for which values. Reads the converter of the book, not the pdf, so it takes one
book repository (see `line_order.py`).

```bash
uv run python metrology/geometry_overrides.py ../jejune_doc_The_Mind_Illuminated
```

### `raised_marks.py`: the marks that a declaration by style would drop

For a book whose footnote references are set in a size that other text shares,
applies the declaration by style (`raised_mark_minimum_offset`, see
`docs/rules_configurable.md`, rule `FootnoteMarkIsDropped`) to the pdf and lists
the marks it would drop, with the offsets seen, the page and the text that
precedes each. It also lists the digits of the style that stay in the text, to
check that no reference is among them. Reads the pdf only; the declaration is
given on the command line.

```bash
uv run python metrology/raised_marks.py PDF_FILE_OR_BOOK_REPOSITORY [...] \
  --reference-size TENTHS --minimum-offset POINTS --maximum-offset POINTS \
  [--tolerance POINTS] [--every N]
```

`geometry_candidate.py` proposes the three numbers (section "Candidate
declaration of the raised marks by style").

### `font_pairs.py`: what a font is used for

The (font, size) pairs of a pdf that set a few spans, with their number of spans
and how many are alone on their line, next to the body size. A narrower view of
the style candidates of `geometry_candidate.py`, to answer "what is this bold
font?".

```bash
uv run python metrology/font_pairs.py PDF_FILE_OR_BOOK_REPOSITORY [...] \
  [--font TEXT] [--minimum-spans N] [--every N] [--tolerance POINTS]
```

`--font` keeps the fonts whose name holds the text (`--font Cronos`).

### `line_order.py`: are the lines of the pages in the order of the page?

Measures what the rule `ReadingOrderIsLineOrder` asserts: for the book, the
pages where a line stands above the line that precedes it, and the warnings that
the rule raised during the extraction (they are raised only when the book
declares the rule). Reads the pdf (the `pdf_file` of the manifest) **and** the
converter of the book.

```bash
uv run python metrology/line_order.py ../jejune_doc_Zen_Flesh_Zen_Bones
```

The argument is the clone of the book repository, and one only per run: every
book names its module `StructuralInfo`. A book whose `Convert/` has no `StructuralInfo.py`
(Rob Burbea, whose converter is `Convert/main.py`) cannot be measured by the
tools that read the converter: the import fails with
`No module named 'StructuralInfo'`.

## A book that needs a dependency: `roman`

`line_order.py` and `geometry_overrides.py` import `Convert/StructuralInfo.py` of
the book, so they need what that file imports. Collecting Gold Dust and
Mastering the Core Teachings of the Buddha import `roman` (declared in their own
`Convert/pyproject.toml`, and installed in their Docker image), which the
environment of this package does not hold, and the import fails with
`No module named 'roman'`. The package does not depend on `roman`: add it for
the run only.

```bash
uv run --with roman python metrology/line_order.py \
  ../jejune_doc_Collecting_Gold_Dust
```

The tools that read the pdf only (`geometry_candidate.py`, `font_pairs.py`)
never need it.

## Adding a tool

- Read the pdf (or the book through `BookUnderMeasure`), print Markdown or plain
  text to the standard output, write nothing to a repository.
- Parameters on the command line, none in the code: a tool that works for one
  book only does not belong here.
- Name the tool for what it measures, and add it to the list above.
