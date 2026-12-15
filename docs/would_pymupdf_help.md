# What pymupdf would help

The converter reads the pdf with pypdf (the text in layout mode, then a second
extraction with the visitor of pypdf for the fonts). It does not import pymupdf.
pymupdf is nevertheless installed with the converters of the books:
`markdown-pdf` depends on it (see `Convert/uv.lock` of a book) and a book uses
it to write its pdf. This note keeps track of the problems that importing it in
the converter would help, and of what it would cost.

## Problems that it would help

### 1. Absolute indentation

The layout text of pypdf counts the indentation of a line in spaces from the
leftmost text of its page. Two lines that are aligned the same in the pdf may
then be indented differently on two pages.

- Example (The Mind Illuminated, pages 106 and 107, the Seven Problems): the
  numbered list is aligned at x = 89 on both pages, the body text is at x = 72.
  On page 106 the leftmost text is the body, the list is indented by 3. On page
  107 the leftmost text is a table, at x = 83: the list is indented by 1 and
  the paragraph breaking pattern of the book (a line indented by 3) does not cut
  its items. The book works around it with a `typo_and_fix` on that page.
- `PageFirstLineIndentation` could only compare two lines of the same page for
  the same reason; it now compares the x in points of the geometry layer.
- `get_text("dict")` of pymupdf gives the x of each line.
- pypdf's own visitor (`visitor_text`) also gives the text matrix, hence a
  position: this one does not need pymupdf.

### 2. The font of the first words of a paragraph

pymupdf gives, per line, the spans with their font, size and box.

- `ImplicitListAnnotator` tells the lead word of an item by looking for the text
  of the paragraph among the fragments of that font on the page (see
  `implicit_lists.md`): a heuristic, not the place of the paragraph.
- The fonts of the pages come from a second extraction of every page (the
  geometry layer, `FragmentReader`, since `PageFontRegistry` was removed).

### 3. Lines that mix fonts, and geometry

- The titles of the pictures (e.g. "Progressive Unification of Mind", set in
  `CronosPro-SemiboldCapt`, at y = 122 on page 295) stand in the text next to
  what is above or below the picture: with the boxes of the lines, a title could
  be told from the text it is glued to.
- The rule `CaptionIsSetInACaptionFont` finds blocks of lines set entirely in a
  caption font: a line that mixes fonts is not part of a block.
- The positions of the illustrations (rule `IllustrationRepeatingBodyIsDropped`).

### 4. Tables

`page.find_tables()` of pymupdf could replace part of the regular expressions of
the `TableDeclaration`s of a book (not verified).

### 5. Reading order and columns

The blocks of pymupdf could give the reading order and the columns (rule
`ReadingOrderIsLineOrder`) instead of the layout text.

## Costs and risks

- Every output changes: the splitting of the paragraphs, `test_text_extractor`,
  `PageTopLinesRegistry`.
- The license of pymupdf (AGPL, or a commercial one) has to be checked for a
  library.
- A direct dependency of the converter instead of one of the converters of the
  books.

## Evidence kept from the analysis

- x of the lines of the Seven Problems list, pages 106 and 107: 89. Body text:
  72. Text of the table of page 107: 83.
- Fonts of the lead words in The Mind Illuminated: `MinionPro-Bold` 14.4 for
  "Goal:", "Obstacles:", "Skills:", "Method:", "Mastery:" and the numbers of the
  Seven Problems; `MinionPro-BoldIt` 14.4 for the lead phrases of the diagram
  "Progressive Unification of Mind" and for the glossary terms inside the text.
