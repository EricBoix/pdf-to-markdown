# Design contract: exact geometry, never computed thresholds

This document states how the package may use the geometry of a page (the
positions and sizes of the text, as the pypdf visitor gives them). Read it
before writing any code or any rule that reads a position, a size or a
baseline.

## Two ways to use geometry

A page gives measures as decimal numbers in points: a baseline at
`65.5876456783`, a font size of `5.8`. Two ways to decide with them:

- Computational geometry (refused). The algorithm compares decimal numbers
  with thresholds that it computes on the fly from the data of the page: a
  median size of the page, a tolerance that is half the largest font size of a
  line, `if 64.943273428 < baseline < 65.432324`. The decision depends on
  rounding noise, on the producer of the PDF, on the version of pypdf. Two pages
  of one book can obey two different rules. The result may change from one run
  or one machine to another, and nobody can check it by looking at the page.
- Exact geometry (retained). The algorithm acts on exact units only: whole
  numbers of points, numbers of characters, classes that a person declared. A
  decision compares integers with integers.

The distinction is the one of the exact geometric computation paradigm
(CGAL's exact predicates): a geometric decision must not depend on the noise
of the floating point computation. The package does not use CGAL; it keeps the
discipline.

## Rules

- A decision taken at conversion time compares whole numbers (points, sizes
  rounded to the point, counts of characters) with whole numbers that the
  doc-steward declares in the configuration of the book. No decimal literal and
  no threshold derived from the data of a page (median, ratio, percentage) in a
  decision.
- A measure becomes a whole number in one place only (rounding to the point,
  the quantum being declared). Nothing downstream reads the decimal number.
- What a footnote reference, a drop cap, a column or a heading is: a belief of
  the doc-steward, declared in the book (a rule of the family of `TypoRule`,
  which the steward can turn off), never inferred by the code. The steward
  asserts it by looking at the page (this one is a footnote, that one is not).
  Whole numbers that the declaration holds (a size of reference, a tolerance in
  points) are asserted the same way.
- Evaluation tools help the steward to find the values to declare. They are not
  the converter: they may compute decimals, medians and statistics freely
  (`docs/Layout_vs_position/` is one). They report the margin: how close to a
  declared value the nearest measures are. A value is declared when no measure
  lies near the boundary it makes.
- A fact about a page that the text does not tell, such as the flag
  `paragraph_fits_on_page` (the paragraph that ends the page is not continued on
  the next one), is a belief of the steward, declared page by page. The geometry
  may suggest candidates (the pages whose last line is short, in the evaluation
  tool), it does not infer the flag: the declared pages and the pages with a short
  last line overlap, a paragraph may end on a full line (the last page of a
  chapter) and a short line may be no end of paragraph. The right edge of a span
  that the pypdf font widths give is not reliable either: it fails on the fonts
  of type 0 (The Mind Illuminated, Zen).
- The same PDF and the same declaration give the same output on every machine
  and with every version of pypdf that gives the same whole numbers. The
  catalog validation (golden Markdown) is the check.
- The geometry annotates, it does not decide alone: see
  `design_positional_referencing.md` (the text of the page is not rebuilt from
  fragments, the references do not change).

## Example: footnote reference

- Refused: "a fragment is a superscript when its size is under 0.6 times the
  median size of the page and its baseline is raised by 0.3 times its size".
- Retained: the book declares the sizes of its references (`58`, the effective
  size in tenths of a point, in the style `footnote_reference` of its geometry)
  and a tolerance of the baseline in whole points. The code compares the size
  of a fragment, read once in tenths (`FragmentSize`), with the declared sizes,
  and its baseline, rounded to the point, with the rounded baseline of the line.

## Two layers

- The geometry layer builds the lines and the spans of a page (Page, Line,
  Span) from the fragments of the visitor. It rounds the measures, groups the
  fragments into lines, attaches the raised marks and the initials to their
  line and flags them, all from whole numbers declared by the book. It gives no
  meaning to what it flags and does not depend on any rule being on or off.
- The rule layer holds the rules of the doc-steward (`TypoRule` and its kinds,
  a `TypoGeometryRule` for a rule that reads the geometry). A rule reads what
  the geometry layer produced and decides what the text does with it. A rule
  is a declared belief that can be turned off.

## Not settled

- The quantum: one point for every book? The pages are 468, 536, 595 or 612
  points wide.
- The margin: an experiment on four books (rounding, floor, ceiling, a
  half-point quantum, noise of 0.01 pt) found no page that changes verdict;
  a noise of 0.1 pt flips a few pages of one book. What counts is not the
  rounding boundary of a baseline but how close a difference of baselines lies
  to a declared number. What the tool reports about it, and what the steward
  does with a book that has such differences.
- Declared per book or per page (the pages of the illuminations are declared
  per page).
- A test that forbids decimal literals in the geometry code of the package.
