# Design note: the flow of blocks

Step 7 of item 2 turns the passes that reshape a document (`SectionDropper`,
the three merges of `ParagraphMerger`, `BlockquoteDeduplicator`,
`ImplicitListItemArranger`, `DroppedFootnoteMarkPlacer`) from in-place surgery on
a shared tree into pure functions over immutable values. This note designs the
values, the way each pass is moved onto them without changing the markdown, and
the order of the moves. Read `design_stages.md` first (the passes, what they
read, what must run before them).

It was written from the code of `SectionDropper`, `BlockquoteDeduplicator`,
`ImplicitListItemArranger`, `Model.py` and `DocumentBuilder`, and from the
documentation of `ParagraphMerger`. A statement marked *to confirm* has not been
checked in the code that it concerns.

## What a pass sees today, and what it should see

Today a pass walks the tree (`level.get_sublevels()`, the parents,
`leaves_in_reading_order()`), removes, moves and merges objects that other passes
and the page records hold references to, and relies on being run after the
previous pass. The values below make the input and the output of each pass
explicit, so that a pass can be tested alone and its order is a visible
composition.

The constraint is the one of the whole item: the markdown of every book stays
byte for byte the same. Each move ends with `uv run --extra dev pytest`, the
skill validate-converters, and one commit.

## The values

All of them are frozen dataclasses. Collections are tuples.

- **`BlockId`**: an integer given to each block when the blocks are made, in
  reading order, never reused. A block that survives a pass keeps its id; a block
  that a pass merges into another disappears with its id; a block that a pass
  cuts in two keeps its id on the first part (see "The anchors of the records").
- **`FlowSentence`**: the text, the page layout (`PageLayout`, already a frozen
  value), `line_end_after_words`, and `dropped_footnote_marks` (empty until the
  last pass). What `Sentence` holds, without the number (see `Numbering`) nor the
  parent.
- **`HeadingBlock`**: `id`, `name`, `depth` (1 for a top level chapter, 2 and
  more for a sub-chapter, a section...), `label`, `page_layout`. A top level
  chapter also carries the pages it spans (`page_numbers`): the merge of the
  paragraphs cut by a page reads them (`top_level_chapter.pages` today). The
  chapter does not keep the pypdf pages: nothing after the breaking of the
  levels reads them (*to confirm*).
- **`ParagraphBlock`**: `id`, `kind` (paragraph, blockquote, box, caption),
  `sentences`, `page_layout`, `depth`, `is_one_printed_line`. The text of the
  paragraph is derived from the sentences (today `Paragraph.text` is scaffolding
  of the breaking of the levels, that no pass after it reads).
- **`TableBlock`**: `id`, `name`, `caption`, `rows` (tuple of tuples, the
  `SpanningCellText` of the cells kept), `has_column_headings`, `page_layout`,
  `depth`.
- **`Flow`**: the `blocks` of the whole book in reading order and the page
  records. The title, the publication information, `knows_pages` and the writer
  settings stay on the `Document` until the end, when the tree is built from the
  flow (`TreeBuilder.fill` repopulates the document it is given, which keeps the
  `Document` object that the converters of the books hold). The hierarchy is
  carried by depths, not by nesting: a heading holds the blocks that follow it up
  to the next block whose depth is not deeper than its own. A paragraph or a
  table carries the depth of the level that holds it (0 for the document):
  position alone cannot tell a paragraph held by a sub-chapter from the one
  that follows the sub-chapter in its chapter.
- **`PageRecord`** (exists, see `PageRecord.py`): kept next to the blocks, in
  `Flow.page_records`.

The placements of the lists (`implicit_list_placement`,
`numbered_list_placement`) and the numbers are not part of a block: they are
computed from the final structure, by `ListAnnotationPass` and `Numbering`.

## The anchors of the records

A `PageRecord` of kind `DROPPED_ELEMENT` stands "just before the element that
followed" or "just after the one that preceded" the dropped one. Today `before`
and `after` are the tree objects themselves, and `PagePlacer` finds them again by
identity (a note whose element is gone is warned about, not written).

In the flow:

- the anchor of an element is the `BlockId` of the first block of the element: its
  own block for a paragraph or a table, its heading for a section (the element
  then spans the blocks up to the next heading of the same or a smaller depth);
- the passes that run after the record was made keep the ids of the blocks that
  stay, as stated above, so an anchor stays valid or becomes stale exactly where
  the identity anchor does today. *To confirm* on the arranger, which cuts a
  paragraph in several: the first part must keep the id, as the original
  paragraph object does today, or the position of a note changes;
- when the tree is built from the flow, each anchor is translated into the object
  built for that block, and `PagePlacer` stays what it is: a function of the
  final tree and of the records.

The anchors are therefore positions in the reading order of the blocks, as the
plan asks, and no object identity crosses a pass.

## The two ends: Tree to Flow, Flow to Tree

- **`FlowReader.read(document) -> Flow`**: walks a built tree and gives its
  blocks. **`TreeBuilder.build(flow) -> Document`**: builds the tree back, with
  its parents, and translates the anchors.
- Together they let one pass be moved at a time: the pipeline runs the tree
  passes, reads the tree into a flow, runs the converted pass on the flow, and
  builds the tree again for the passes that are not converted yet. The round trip
  (tree to flow to tree) must change nothing: a test writes the markdown of every
  fixture before and after a round trip, and the skill checks it on the books.
- When the last pass of the reshaping is converted, the round trips between them
  disappear: the flow is made once (see the last step), the passes are composed
  on it, and the tree is built once, at the end. `TreeBuilder` is the "Tree"
  stage of the plan, and the first thing that item 3 changes (its output types are
  the pure semantic model).

## The passes on the flow

Each is a function `Flow -> Flow`, given the structural information and the
diagnostics it needs. The ones that also produce evidence return it next to the
flow.

- **`SectionDropper`**: drops the heading whose title the book designates and the
  blocks of its span. Adds a record per dropped section (anchored as above). The
  titles never met raise a `ConverterError`, as today. The sibling of a section
  (what "staying before" and "staying after" mean today) is the next or previous
  element of the same parent: a heading of the same depth, or a leaf directly
  under the parent. Smallest of the passes: it comes first.
- **`BlockquoteDeduplicator`**: drops the blockquote blocks whose text repeats
  whole sentences of a paragraph of their page or of the page before or after
  (the pages a paragraph lies on come from the layouts of its sentences). Adds a
  record per blockquote. Reads `leaves_in_reading_order()` today: on the flow it
  is the sequence of the paragraph blocks.
- **`ImplicitListItemArranger`**: cuts the paragraph blocks that hold several
  items and merges the paragraphs that go on with the item above them. Reads the
  list declarations and the geometry of the pages (the settings). Creates blocks
  (ids for the new parts, see above).
- **`ParagraphMerger`** (three functions, in this order: blockquotes, captions,
  paragraphs): merges the two halves of an element that a page break cut. On the
  flow, the test "the two halves share the same parent" is "no heading stands
  between them", the page breaks to mend come from the `page_numbers` of the top
  level chapter headings, and blockquotes and captions are skipped by kind,
  not by type. Returns, next to the flow, the `PageBreakSeen` evidence that
  the rule recommendations read (`PageBreaksMerged`). Largest
  pass (568 lines): its own sub-plan, after the others.
- **`DroppedFootnoteMarkPlacer`**: returns the flow whose sentences carry their
  `dropped_footnote_marks`. It searches the letters of the sentences of the whole
  book, so it comes last.

## The order of the moves

1. **The values and the two ends** (no pass moved): `FlowSentence`, the blocks,
   `Flow`, `FlowReader`, `TreeBuilder`, with the round-trip test on every fixture
   and, in the pipeline, nothing yet. Validation: unchanged. DONE (2026-12-22):
   `tests/test_flow.py`; a temporary round trip of the finished document and of
   its records, put in `build_document` before the page plan and removed after,
   gave the six books unchanged.
2. **`SectionDropper`** on the flow, through the two ends. The old tree version
   stays until the validation passes and the equivalence test (same markdown on
   every fixture, old and new) is green, then is deleted. DONE (2026-12-22):
   `SectionDropper.drop(flow)`, equivalent to the old method on eight scenarios
   (tree, records and warnings) before it was deleted; the six books unchanged.
   Only two of the books drop a section (one note each in their references): the
   edge cases rest on the unit tests, `tests/test_section_dropper_flow.py`.
3. **`BlockquoteDeduplicator`**, the same way. DONE (2026-12-22):
   `BlockquoteDeduplicator.drop(flow)`, equivalent to the old method on eleven
   scenarios before it was deleted; the six books unchanged, among them 18
   dropped quotes of The_Mind_Illuminated. The rule
   `BlockquoteRepeatingParagraphIsDropped.is_made_of_whole_sentences` takes the
   texts of the sentences, no longer a model paragraph. The records of the
   sections go through this step (their anchors would be lost by the round
   trip), and come back in the order that `PagePlacer` was given before.
4. **`ImplicitListItemArranger`**, the same way. The anchors on a cut paragraph
   are checked here. DONE (2026-12-22): `ImplicitListItemArranger.arrange(flow)`;
   the first part of a cut paragraph keeps its id (checked against the old
   method, anchors included), the other parts have new ids, a merged paragraph
   is gone with its id. Equivalent to the old method on nine scenarios before it
   was deleted, and the 68 tests of `test_implicit_list.py`, ported, say the rest;
   the books unchanged, three of which declare implicit lists (Four_Hundred_Stanzas,
   Mastering, The_Mind_Illuminated).
5. **The three merges of `ParagraphMerger`**, one function at a time, each
   with its equivalence test; the `PageBreakSeen` evidence moves to the return value.
   After this step the passes 5 to 10 of `design_stages.md` stand next to each
   other, and the round trips between them are removed: one flow, one tree.
   DONE (2026-12-23): `ParagraphMerger.merge_blockquotes`, `merge_captions` and
   `merge_paragraphs`, each validated on the books and committed alone before the
   tree versions were deleted (equivalent on 14, 8 and 18 scenarios: trees,
   anchors of the records, warnings, evidence). The scenarios are now explicit
   expectations (`tests/test_paragraph_merger_flow.py`). The evidence first went
   to `ParagraphMerger.page_breaks_seen`; since 2026-12-28 each merge returns a
   `PageBreaksMerged` (the flow and the evidence), and the attribute is gone. In
   `DocumentBuilder.build_document` the document is read once, the six passes
   (sections, three merges, blockquotes, implicit list items) are composed on
   the flow, and the tree is built once.
6. **`DroppedFootnoteMarkPlacer`** on the flow. DONE (2026-12-23):
   `DroppedFootnoteMarkPlacer.place(flow, marks)`. It needed the rules of the
   whole document on the flow first (the placer counts the words of the final
   text, and a rule that repairs hyphenated words changes them):
   `TypoRuleForDocument.apply_to_flow(flow, diagnostics)` replaces
   `apply_to_document`, and the rule of Mastering_the_Core_Teachings (the only
   one of the corpus) was adapted in its own repository. Both now run on the
   flow, before the tree is built; the page plan and the list annotation run
   after them. The six converters unchanged.
7. **The blocks are made without a tree**: `LevelBreaker` (the splitting of the
   levels by their names, carried from a page to the next) produces headings and
   blocks directly instead of building the hierarchy while it splits, `FlowReader`
   goes, and the tree is built once by `TreeBuilder`. This is the largest design
   question of the item (see below), and the last move. DONE (2026-12-23), in
   three steps: `BlockMaker` (the leaves), `BlockBreaker`, `BlockSequence` and
   `DocumentBlockBreaker` beside the tree path with a temporary check that both
   flows are equal on every book, then the switch: `build_document` takes the
   flow from `DocumentBlockBreaker`, `LevelBreaker` and the `break_*` handlers
   of `DocumentBuilder` are deleted. See `design_level_breaking.md`. What is left
   of `FlowReader`: the tests, and nothing in the pipeline. Then 7d
   (`DocumentBreaker` returns `ChapterPages`, no document is built before the
   end) and step 8 (building leaves the constructor, `get_document()` builds
   once).

## What is left to decide

1. Settled by move 7.
   **`LevelBreaker` as a producer of blocks.** It built the hierarchy with
   `break_level_callback` and `continue_callback`, calling back into the builder,
   and carries a name that ends a text to the next one. A flat sequence of
   headings must give the same chapters and the same pages. Needs its own reading
   of `LevelBreaker` (446 lines), and probably its own note, before move 7.
2. **The evidence of the passes** (`PageBreakSeen`, the unmatched titles, the
   notes): returned next to the flow, as proposed, or gathered in a typed
   `PassReport` that the pipeline collects. The first is simpler; the second is
   better if more passes return evidence.
3. **Sentences in the flow from the start.** The merges and the arranger move
   sentences from a paragraph to another, so the flow holds sentences, not
   text to be cut later. *To confirm* in `ParagraphMerger`: whether the merge
   of two sentences across a page break (a sentence cut by the page) is a
   merge of sentences or of paragraphs only.
4. **`ListAnnotationPass` as a function of the flow** that returns the placements
   by block, instead of writing them on the paragraphs. Not in the moves above:
   it works on the final tree, as `Numbering` does, until item 3.
5. **Where the values live.** One module per value (the style of the package), in
   the converter package, like `PageRecord`.
6. **The names.** `Flow`, `Block`, `TreeBuilder`, `FlowReader` are proposals.

## Why not mutate a private copy

The alternative, cheaper for `ParagraphMerger`, is a pass that works on a private
mutable copy and freezes its result. It was rejected for the reason the whole item
gives: the cleanest code, even if the quest is longer. A pass that is a function
of immutable values can be called twice, tested on three blocks, and composed in
another order without a warning from the code.
