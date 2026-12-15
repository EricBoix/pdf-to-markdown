# Observations

- Line-level fallback keeps geometry on 98.7 to 100 % of the layout lines, and
  loses 5 to 10 times fewer lines than page-level fallback (MCTB2: 226 lines
  against 2139).
- The first 12 unmatched lines kept for each book show two kinds of failure.
  On Collecting Gold Dust and MCTB2, most show a stray or a missing first
  letter, which looks like a drop capital: "f you have not yet read the
  Foreword", "Ttranslate it in various ways", "Wwords. As such", "Ytime.".
  On The Mind Illuminated they are the multi-column tables of pages 449 and
  450, whose cells are interleaved. The drop capital is read from these 12
  examples per book only.
- The first words of the failing pages (section "Pages that do not align")
  show where they are. All 11 failing pages of Collecting Gold Dust, and 71 of
  the 76 of MCTB2, start with a chapter or section title ("1. INTRODUCTION",
  "Acknowledgements"): the pages that open a chapter. The other 5 of MCTB2 are
  pages 310 to 314, the rotated text.
- Why the chapter openings fail (MCTB2 page 26 inspected, then a test on all
  the failing pages). A chapter opens with a drop capital: a fragment set at
  28.6 pt where the text is 10 pt, hanging over two lines. With the tolerance
  tied to the font size (S1), the tolerance of the line holding that fragment
  is 0.5 times 28.6, that is 14.3 pt, which is more than the 13 pt between two
  lines of text: grouping merges three lines into one geometry line, whose key
  matches nothing. With the fixed 3 pt tolerance (S0), 67 of the 76 failing
  pages of MCTB2 align. The 9 others are pages 61, 157, 194 and 216 (reading
  order, which the earlier survey already listed) and 310 to 314 (rotated
  text).
- No book has a tie: no layout line ever has two identical geometry lines left
  over. The padding was therefore never needed as a tiebreaker, and this run
  neither supports nor refutes its value for tables.
- x_int predicts x_pt well (median error 0.05 to 0.61 points per page fit), so
  it is usable as a cross-check.
- Matching the leftover lines out of order (S2) recovers 2 lines on The Mind
  Illuminated and none elsewhere: reading order is not what fails.
- Merging two or three geometry lines into one layout line (S4) takes The Mind
  Illuminated from 568 to 576 pages aligned (the run-in headings, and page 107).
  Pages 449 and 450, which hold multi-column tables, still fail.
- The size-tied tolerance (S1, 0.5 times the font size) is worse than the fixed
  3 points (S0) on Collecting Gold Dust (160 to 149) and on MCTB2 (548 to 544).
  The earlier check of the plan reported the opposite for MCTB2 with a larger
  tolerance. The cause is the drop capitals (see above): the tolerance takes
  the larger font size of the line, and a drop capital inflates it. The S1 rule
  is the problem, not the idea of a tolerance tied to the font size.
- MCTB2 keeps 75 failing pages after S4: 71 chapter openings and 4 pages of
  rotated text (310 to 313). 67 of the chapter openings would align with the
  fixed tolerance. The other 4 (pages 61, 157, 194 and 216) fail for another
  reason, a reading order that differs.
