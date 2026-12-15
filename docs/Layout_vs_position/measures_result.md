# Measures of the alignment of layout lines and geometry lines

Result of one execution of `align_measure.py` (see `README.md` for the stages
and the fields).

Page numbers in this document are 0-based indexes of the pages of the PDF
file, as pypdf counts them (`reader.pages[index]`). They are neither the page
numbers shown by a PDF viewer, which start at 1 (index 449 is page 450 in a
viewer), nor the page numbers printed in the book.

## Conditions

- Date: 2026-12-14.
- Code: pdf-to-markdown `05aebcc`.
- pypdf 7.1.0.
- PDF files: the `original_data` of the catalog books, at Collecting Gold Dust
  `942bd01`, MCTB2 `69376d2`, The Mind Illuminated `b50c1b5`, Zen Flesh Zen
  Bones `2ee0b9c`.
- The tool is not committed yet. The Python files of the package are not read
  by it.

## Stages, as the Python code defines them

The stages are cumulative steps of the class `AlignmentMeasure` in
`align_measure.py`. Every page is measured at every stage, on the same
fragments and the same layout lines. Before grouping, `read_fragments` drops
the empty fragments, the rotated ones (`abs(matrix[0]) < abs(matrix[1])`) and
those at a negative x_pt.

- **S0**: `group_lines(size_tied=False)`. A fragment joins the current
  geometry line when its baseline is within `FIXED_TOLERANCE` (3.0 points) of
  the line. Then `match_in_order`: the keys of the layout lines and of the
  geometry lines go through `difflib.SequenceMatcher`, and equal keys in the
  same order are matched.
- **S1**: the same matching, with `group_lines(size_tied=True)`. The tolerance
  is `SIZE_TOLERANCE_FACTOR` (0.5) times the larger font size of the line and
  of the fragment, in points.
- **S2**: S1, then `match_leftovers(use_x_int=False)`. A layout line still
  unmatched takes an equal geometry line anywhere on the page. When several
  are equal (a tie), the first in page order wins.
- **S3**: S2, but `match_leftovers(use_x_int=True)`. A tie goes to the
  geometry line whose x_pt is nearest to `intercept + slope * x_int`, a line
  fitted on the page by `fit_x_int_to_x_pt` from the pairs of S1. Without a
  tie, S3 is identical to S2.
- **S4**: S3, then `merge_runs`. A layout line still unmatched takes two or
  three geometry lines (`MAXIMUM_MERGED_LINES`, 3) that are still free and
  consecutive in the list of free lines, and whose keys, sorted by x_pt and
  concatenated, equal its key.

A page is aligned at a stage when every layout line is matched and every
geometry line is used. A key is the text of a line without any whitespace.

## Pages aligned, by stage

| Book | Pages | S0 | S1 | S2 | S3 | S4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Zen Flesh Zen Bones | 209 | 208 | 209 | 209 | 209 | 209 |
| Collecting Gold Dust | 160 | 160 | 149 | 149 | 149 | 149 |
| The Mind Illuminated | 578 | 568 | 568 | 568 | 568 | 576 |
| MCTB2 | 620 | 548 | 544 | 544 | 544 | 545 |

## Layout lines matched, by stage

| Book | Lines | S0 | S1 | S2 | S3 | S4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Zen Flesh Zen Bones | 3397 | 3396 | 3397 | 3397 | 3397 | 3397 |
| Collecting Gold Dust | 2557 | 2557 | 2524 | 2524 | 2524 | 2524 |
| The Mind Illuminated | 17063 | 17023 | 17025 | 17025 | 17025 | 17050 |
| MCTB2 | 23205 | 23105 | 22969 | 22969 | 22969 | 22979 |

## Pages that do not align

The pages that do not align at S1, each with the first words of its first
non-empty layout line, to recognise the page. A page marked "fixed at S4"
aligns at S4. S4 only adds matches, so every page that fails at S4 is also in
these lists.

### Zen Flesh Zen Bones

0 pages fail at S1, 0 at S4 (no page fails).

### Collecting Gold Dust

11 pages fail at S1, 11 at S4.

- page 7: Acknowledgements
- page 9: Dear Reader
- page 15: On Language
- page 21: A Note from the Teacher
- page 43: Mindfulness is a Lifestyle Change
- page 65: Take a Closer Look
- page 79: Reflect. Learn. Keep Going.
- page 91: Day-to-Day
- page 125: A Lighter Approach
- page 135: Continuing the Work
- page 145: Appendix: Mindfulness in Brief

### The Mind Illuminated

10 pages fail at S1, 2 at S4.

- page 32: distinct parts: One through Three are the Stages (fixed at S4)
- page 73: TABLE 3. PREPARATION FOR MEDITATION (fixed at S4)
- page 97: ashamed” of behaving that way; and “I’m afraid.” (fixed at S4)
- page 98: AGITATION DUE TO consequences for past optimism. Joy (fixed at S4)
- page 107: of fulfilling a strong Desire, or even the (fixed at S4)
- page 108: Decreased mental energy leads to dullness, then (fixed at S4)
- page 449: In the same way, the Lite and Very
- page 450: Awareness: pīti and sukha (as Awareness: pīti and
- page 451: sensations may continue faintly Awareness: upekkhā replaces
  Awareness: (fixed at S4)
- page 492: Notes (fixed at S4)

### MCTB2

76 pages fail at S1, 75 at S4.

- page 26: 1. INTRODUCTION
- page 29: 2. MORALITY, THE FIRST AND LAST TRAINING
- page 36: 3. CONCENTRATION, THE SECOND TRAINING
- page 40: 4. WISDOM, THE THIRD TRAINING
- page 44: 5. THE THREE CHARACTERISTICS
- page 61: 6. THE FIVE SPIRITUAL FACULTIES
- page 66: 7. THE SEVEN FACTORS OF AWAKENING
- page 81: 8. THE THREE TRAININGS REVISITED
- page 88: 9. THE FOUR NOBLE TRUTHS
- page 94: 10. OBJECTS FOR INSIGHT PRACTICES
- page 99: 11. ON TEACHERS
- page 109: 12. DAILY LIFE AND RETREATS
- page 111: 13. A FEW ODDS AND ENDS ABOUT RETREATS
- page 117: 14. POST-RETREAT ADVICE
- page 119: 15. POSTURES
- page 122: 16. RESOLVE
- page 126: 17. INTRODUCTION TO PARTS TWO THROUGH FIVE
- page 129: 18. BUDDHISM VERSUS THE BUDDHA a
- page 133: 19. CONTENT AND ULTIMATE REALITY a
- page 138: 20. WHAT WENT WRONG? a
- page 145: 21. A CLEAR GOAL
- page 152: 22. HARNESSING THE ENERGY OF THE DEFILEMENTS
- page 157: 23. RIGHT THOUGHT AND THE AUGEAN STABLES
- page 160: 24. FROM CONTENT TO INSIGHT
- page 166: 25. INTRODUCTION TO PART THREE
- page 168: 26. THE WIDE WORLD OF JHANA
- page 179: 27. THE CONCENTRATION STATES (SHAMATHA JHANAS)
- page 194: 28. THE FORMLESS REALMS
- page 204: 29. KASINA PRACTICE
- page 216: 30. THE PROGRESS OF INSIGHT
- page 282: 31. THE THREE DOORS
- page 288: 32. “WHAT WAS THAT?”
- page 296: 33. REVIEW
- page 301: 34. THE VIPASSANA JHANAS
- page 310: THE VIPASSANA JHANAS 287
- page 311: 288 MASTERING THE CORE TEACHINGS OF THE BUDDHA
- page 312: THE VIPASSANA JHANAS 289
- page 313: 290 MASTERING THE CORE TEACHINGS OF THE BUDDHA
- page 314: THE VIPASSANA JHANAS 291 (fixed at S4)
- page 317: 35. HOW THE MAPS HELP
- page 323: 36. BEYOND FIRST PATH (“WHAT NEXT?”)
- page 334: 37. MODELS OF THE STAGES OF AWAKENING a
- page 439: 38. INTEGRATION
- page 443: 39. IT IS POSSIBLE!
- page 445: 40. MORE ON THE “MUSHROOM FACTOR”a
- page 454: 41. SO, WHO THE HECK IS DANIEL M.
- page 460: 42. BACKSTORY
- page 464: 43. THE EARLY YEARS
- page 470: 44. BODYSURFING
- page 472: 45. COLLEGE AND PRE-BUDDHIST EXPLORATION
- page 474: 46. THE MIDDLE YEARS
- page 478: 47. THANK U, INDIA
- page 485: 48. THE FIRST BODH GAYA RETREAT
- page 487: 49. THE FIRST MBMC RETREAT
- page 492: 50. THE DARK NIGHT GETS UGLY
- page 494: 51. THE SECOND BODH GAYA RETREAT
- page 498: 52. THE GREAT STREAM ENTERER
- page 501: 53. DHARMA POWER, DHARMA POISON
- page 503: 54. THE MIDDLE PATHS
- page 512: 55. MAP FAILURE
- page 516: 56. WANDERING
- page 519: 57. KASINAS, POWERS, AND RETREATS
- page 521: 58. INTRODUCTION TO THE POWERS
- page 524: 59. ARE THE POWERS REAL?
- page 525: 60. PARADIGM FLUENCY
- page 528: 61. CRAZY?
- page 537: 62. THOSE DAMN FAIRIES …
- page 540: 63. DEFINITIONS OF THE POWERS
- page 542: 64. ETHICS AND THE POWERS
- page 547: 65. HOW TO CULTIVATE THE POWERS
- page 551: 66. MADE PLIANT AND MALLEABLE
- page 554: 67. BENEFITS OF THE POWERS
- page 558: 68. MAGICK AND THE BRAHMA VIHARAS
- page 575: 69. BHAVANA SOCIETY 2001 RETREAT
- page 589: 71. MORE PRACTICAL TIDBITS
- page 595: 72. CONCLUSION AND BEST WISHES

## Unmatched layout lines at S4 (first 12 per book)

The texts are cut at 70 characters by the tool.

### Zen Flesh Zen Bones, unmatched lines

No unmatched layout line.

### Collecting Gold Dust, unmatched lines

- page 7: the late Venerable Shwe Oo Min Sayadaw
- page 7: MBhaddanta Kosalla Mahāthera, who
- page 7: taught me the Dhamma and right attitude for my
- page 9: to notice humor permeating his teachings. Whether it is making an
- page 9: Iobservation on his surroundings or commenting on the environment
- page 9: of the mind, Sayadaw, or “the Teacher” as his disciples fondly call
  hi
- page 15: of clear seeing that is at times difficult to pin down with
- page 15: Wwords. As such, some rules of grammar may be bent a teeny
- page 15: bit. A construct like “the mind is knowing” instead of “the mind
  knows
- page 21: that the dhamma is everything, so it is everywhere, all the
- page 21: Ytime. Don’t lose track of that. You can persevere and continue
- page 21: practicing at home. Practicing the Dhamma includes all the
  practices o

### The Mind Illuminated, unmatched lines

- page 449: are prominent sensations (sukha); energetic pīti Awareness: pīti
  and s
- page 449: sensations may be present in both pleasure and happiness) are
- page 449: attention as well
- page 450: continue, but are no longer pīti sensations are soon Awareness:
  the ni
- page 450: prominent abandoned sukha (as both pleasure and
- page 450: both pleasure and happiness) joins pīti and sukha as happiness •
  Some
- page 450: dominate conscious experience in peripheral awareness are still
  presen
- page 450: sensations continue in the Awareness: awareness of pīti has
  Awareness:
- page 450: background ceased, and sukha (as both ceased, and sukha (as both
- page 450: dominates conscious experience; • Energetic pīti sensations may •
  Ener
- page 450: equanimity begins to emerge disappear entirely from disappear from
  per
- page 450: disappear from peripheral intense enough that some faint •
  Discursive

### MCTB2, unmatched lines

- page 26: f you have not yet read the Foreword and Warning, please do so now.
  Th
- page 26: I often been called a “spiritual path”, and this use of religious
  lang
- page 26: for some people. The Buddhist path can also be thought of in terms
  of
- page 29: he original Pali word for this training is sila, which I am
  translatin
- page 29: Ttranslate it in various ways. Regardless of the word we choose, it
  is
- page 29: people both positively and negatively. If the word “morality”
  bothers
- page 36: oncentration is the ability to steady the mind on whatever you wish
  an
- page 36: Cprofound altered states of consciousness. Training in
  concentration r
- page 36: tion practice, though some of these states can arise spontaneously
  dur
- page 40: he third training in the list is wisdom, in this case a very
  special k
- page 40: Toften call “ultimate” or “fundamental” wisdom. This may also be
  rende
- page 40: ing” or “insight”. The whole trick to this training is to
  understand s

## Padding (x_int) against x_pt

| Book | Ties | x_int changes the choice | Median x_pt fit error |
| --- | ---: | ---: | ---: |
| Zen Flesh Zen Bones | 0 | 0 | 0.61 pt |
| Collecting Gold Dust | 0 | 0 | 0.14 pt |
| The Mind Illuminated | 0 | 0 | 0.05 pt |
| MCTB2 | 0 | 0 | 0.12 pt |

## Coverage when a layout line has no match

Two policies for a layout line that has no match:

- Page-level fallback: a page that is not aligned gets no geometry at all, so
  all its lines fall back to the text without annotation.
- Line-level fallback: only the unmatched lines fall back. The matched lines
  of the same page keep their geometry.

At stage S4:

| Book | Lines | Page-level | Line-level | Lost (page / line) |
| --- | ---: | ---: | ---: | ---: |
| Zen Flesh Zen Bones | 3397 | 3397 (100.00 %) | 3397 (100.00 %) | 0 / 0 |
| Collecting Gold Dust | 2557 | 2380 (93.08 %) | 2524 (98.71 %) | 177 / 33 |
| The Mind Illuminated | 17063 | 16989 (99.57 %) | 17050 (99.92 %) | 74 / 13 |
| MCTB2 | 23205 | 21066 (90.78 %) | 22979 (99.03 %) | 2139 / 226 |

At stage S1:

| Book | Lines | Page-level | Line-level | Lost (page / line) |
| --- | ---: | ---: | ---: | ---: |
| Zen Flesh Zen Bones | 3397 | 3397 (100.00 %) | 3397 (100.00 %) | 0 / 0 |
| Collecting Gold Dust | 2557 | 2380 (93.08 %) | 2524 (98.71 %) | 177 / 33 |
| The Mind Illuminated | 17063 | 16745 (98.14 %) | 17025 (99.78 %) | 318 / 38 |
| MCTB2 | 23205 | 21027 (90.61 %) | 22969 (98.98 %) | 2178 / 236 |

## Observations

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
