# Design note: the passes that build a document, and the stages they become

This document charts how a document is built today
(`DocumentBuilder.build_document`), what each pass reads and changes, and what
must run before it. It is the starting point of the move of the construction to
typed stages: pure functions over immutable values
(Lines, Blocks, Flow, Tree, Markdown).

It was written from the code of `DocumentBuilder` and from the documentation of
each pass. A statement marked *to confirm* has not been checked in the code of
the pass and has to be, before the pass is moved.

## The passes, in the order they run

Before the passes: `ConverterBase.__init__` sets the writing settings of the
document and builds the `DocumentBuilder` (which holds the registries and the
passes) with its complete, frozen `ConversionSettings`. It builds nothing:
`get_document()` calls `build_document()`, once (step 8 of item 2; it used to
run inside the constructor).

Since item 2 the stages are: pages into `ChapterPages` (2), the levels broken
into the blocks of a flow (3, `DocumentBlockBreaker`), the passes 5 to 10 and
13, 14 on that flow (`Flow` to `Flow`), then one tree built from it
(`TreeBuilder`), then the page plan (11), the list annotation (12) and the
numbering. The rows below describe each pass as it was charted before they
moved; the notes under each tell what was done.

1. **Text extraction** (`TextExtractor.extract_all`).
   - Reads the pdf. Gives the text of each page, folded to ASCII, with its
     ellipses spelled one way.
   - Side effect: keeps the geometry of the lines in the
     `PageGeometryRegistry`, aligned with the text. Applies the geometry rules
     and checks the order of the lines of a page (rule `ReadingOrderIsLineOrder`).
   - Before everything: the text is folded here and nowhere else.

2. **Pages into chapters** (`DocumentBreaker.break_document_into_chapters`).
   - Reads the text of the pages and the structural information. Opens a top
     level chapter on each page that declares one and fills it with the texts of
     its pages, each with its page layout.
   - Cuts the tables out of the text (into the `TableRegistry`), applies the
     rules and the sanitizing of the book to the running text, writes the key
     points as pull quotes, repairs the illumination of a page.
   - Side outputs: the page notes (running headers, rotated text), the dropped
     footnote marks, the tables, the geometry. They reach the builder through
     attributes (`page_notes`, `dropped_footnote_marks`) and registries.

3. **Levels into paragraphs and sentences** (`DocumentBlockBreaker.break_chapters`,
   with `BlockBreaker` and `BlockMaker`: blocks without a tree, since move 7 of
   the plan; the tree breaking by `LevelBreaker` is gone).
   - Walks the top level chapters and breaks each text into meso chapters, then
     into paragraphs, then into sentences (`SentencesEndWhereTheEnglishTokenizerSaysSo`),
     and sanitizes the cells of the tables.
   - Marks the blocks set in a caption font when the text reaches the splitter
     of paragraphs (`FontBlockMarker`).
   - Builder and breaker call each other (`break_level_callback`,
     `continue_callback`): the text of a page goes on in the last sublevel of the
     page before, and a name that ends a text is carried to the next one
     (`carried_name`). The state lives in the tree under construction.
   - Calls `renumber_sublevels` after each addition.

4. **Report** (`FontBlockMarker.report_runs_never_read`): warnings only.

5. **Dropped sections** (`SectionDropper.drop`, on the flow of blocks since
   step 7, move 2 of the plan; it was `drop_sections` on the tree).
   - Removes the sections that the book designates by title, with all their
     sublevels. Keeps a note (a `PageRecord`) of each.
   - After step 3: the pages of a dropped section must be attributed to their
     chapter while the document is broken.
   - Before step 8: it prevents a paragraph from being glued to the text of a
     dropped section.

6. **Blockquotes spreading over two pages**
   (`ParagraphMerger.merge_blockquotes`, on the flow of blocks: step 7, move 5
   of the plan).
   - Merges the two halves of a blockquote that a page break cut.
   - Before step 8: when a paragraph is merged, the blockquotes between its
     halves are moved, they must then be whole.

7. **Captions spreading over two pages**
   (`ParagraphMerger.merge_captions`, on the flow of blocks).

8. **Paragraphs spreading over two pages**
   (`ParagraphMerger.merge_paragraphs`, on the flow of blocks).
   - For each page break of a top level chapter, asks the typographic rules
     whether the first sentence of a page continues the last sentence of the
     page before, and merges the two paragraphs when it does and when they
     share the same parent. Blockquotes and captions are no part of the text
     flow and are skipped.
   - Side output: `page_breaks_seen` (returned with the flow, see
     `PageBreaksMerged`), the evidence that the rule recommendations read.
   - The largest pass (568 lines), and the one the plan calls "cross-page
     merging on the finished tree".

9. **Duplicated blockquotes**
   (`BlockquoteDeduplicator.drop`, on the flow of blocks since step 7, move 3
   of the plan; it was `remove_duplicated_blockquotes` on the tree).
   - Drops a blockquote that repeats whole sentences of a paragraph of its page
     or of the page before or after. Keeps a note (a `PageRecord`) of each.
   - After step 8: the paragraphs must be whole to tell a repeat.

10. **Items of the implicit lists** (`ImplicitListItemArranger.arrange`, on the
    flow of blocks since step 7, move 4 of the plan).
    - Cuts the paragraphs that hold several items and merges the paragraphs that
      go on with the item above them.
    - After steps 8 and 9 (the paragraphs are final) and before the page breaks.

11. **Page comments** (`PagePlacer.place`, which was `PageBreakInserter`
    inserting `PageBreak` leaves in the tree: removed by step 6 of the plan).
    - Reads the page of each element and the `PageRecord`s. Makes the
      `PagePlan` of the document, and checks the order of the pages (rule
      `ReadingOrderIsLineOrder`). The tree is left untouched.
    - Last pass that reads the structure.

12. **List annotation** (`ListAnnotationPass.annotate`).
    - Writes on each paragraph its place in the implicit lists, then in the
      numbered lists (which are told which paragraphs are lettered items of an
      implicit list). Reads `document.settings`.
    - After step 11 (the annotators know about the comments that stand between
      two lines). Also run by `MarkdownToDocument`.

13. **Rules of the whole document**
    (`TypoRuleForDocument.apply_to_flow`, on the flow of blocks).
    - For example the repair of the words that the typesetter cut with a
      hyphen, which takes the vocabulary of the whole book as evidence. *To
      confirm*: which of them need the final structure, which need only the
      sentences.

14. **Dropped footnote marks** (`DroppedFootnoteMarkPlacer.place`).
    - Searches the letters of the sentences, read in order, for the context of
      each mark dropped from the pages, and records the mark in the sentence.
    - Last of all: the text of the sentences must be final.

After the passes: `Document.to_markdown` and `MarkdownWriter` write the
markdown, reading the settings through the parents of each paragraph
(`conversion_settings`).

## The couplings that the chart shows

- **Order carried by comments.** Steps 5 to 11 are ordered by sentences in the
  code and in the docstrings, not by anything the code enforces. Each "must run
  before" above is such a constraint.
- **Mutation of one shared tree.** Every pass reads and rewrites the tree that
  the earlier ones left, and merges and drops depend on the exact state the
  previous pass left (the same parent, the pages of the paragraphs).
- **Mutual recursion** between the builder and the level breaker, with state
  carried by the objects of the tree (step 3).
- **Settings in two places.** `ConverterBase` set `document.settings` before
  and after the constructor of the builder; the annotators and the writer
  reached them through the parents of the elements. Removed by step 3 of the
  sequence of the plan: `ConverterBase` builds a complete, frozen
  `ConversionSettings` before the builder, which hands it to `ListAnnotationPass`;
  the model no longer holds it nor imports it. What stays on the document is
  `WritingSettings` (the maximum line length), an option of the writer that
  `Document.to_markdown` hands to `MarkdownWriter`.
- **Numbering as a side effect.** `renumber_sublevels` was called by step 3, by
  the merge of two paragraphs, the droppers and the arranger, and again by
  `MarkdownToDocument`. Nothing outside `Traces.py` (and a debug message of the
  deduplicator) read the numbers. Removed by step 4 of the sequence of the
  plan: one `Numbering` pass numbers the final document, at the end of
  `build_document` and of the reading of a markdown. The debug message of the
  deduplicator quotes the start of the blockquote instead of a number that does
  not exist yet.
- **Side-output channels of several kinds:** registries (`TableRegistry`,
  `PageGeometryRegistry`), attributes read after a pass (`page_notes`,
  `dropped_footnote_marks`, `page_breaks_seen`), lists of notes kept by the
  droppers (`notes`).
- **The page break leaves** stood in the tree, among the elements. The list
  annotators know the comment that stands between two lines of an item and its
  indentation (`NumberedListAnnotator`, `ImplicitListAnnotator`), as the
  writer needs them to place the comment. Removed by step 6 of the plan: the
  tree holds elements only, the comments are in the `PagePlan` that the writer
  reads. What the annotators know about the indentation of a comment is a
  matter of writing, to move to the writer in the next steps.
- **A document wide search at the end** (step 14) that depends on every earlier
  pass leaving the sentences as they will be written.

## The stages they become

The plan of the move (Lines, Blocks, Flow, Tree, Markdown), each stage a pure
function of an immutable value:

- **Lines**: the text of a page with its geometry, aligned (step 1, and what
  step 2 reads from it). Immutable, one value per page, instead of the text plus
  a registry filled on the side.
- **Blocks**: the classified pieces of text in reading order, each with its
  provenance (PDF page, reader page): a heading with its depth and name, a
  paragraph, a blockquote, a caption, a box, a table. Steps 2 and 3 produce
  them, instead of building the hierarchy while they split.
- **Flow**: the blocks of the whole book in reading order, with the page records
  next to them, anchored by position in reading order instead of by the identity
  of an element. The chapters are headings of the flow, not nodes yet.
  - Steps 5 to 10 become functions from a flow to a flow. The merge of step 8
    is a decision on two neighbouring blocks, and the "same parent" test of the
    merge is "the same holder" (done: `_merge_blocks_across_page_break`).
  - The droppers of steps 5 and 9 return the flow without the dropped blocks,
    and the records of their notes.
  - Step 14 becomes a function that returns the flow with the marks recorded in
    its sentences.
- **Tree**: built last from the flow, once. It is the model of item 3, with the
  numbering computed by one function of it (item 3, `PositionalReference`).
- **Markdown**: written from the tree (or the flow) with the page records, with
  the page markers placed by the writer (no `PageBreak` leaves).

The steps 3 to 6 of the sequence of item 2 (explicit settings, numbering as one
final pass, provenance as a frozen value, markers placed by the writer) prepare
this: each removes a coupling from the list above without moving the algorithm
of a pass.

## What is left to decide when the passes are read

1. **Level breaking as blocks.** Settled by move 7 (`design_level_breaking.md`):
   the breaker appends the blocks to a sequence, the tree is built last. It was
   a question when written: `LevelBreaker` built the hierarchy while it
   split the text with the patterns of the names of the levels, carrying names
   from a page to the next. Producing a flat sequence of heading blocks and
   building the hierarchy last must give the same chapters, with the same pages
   attributed to each. This is the largest design question of the stages.
2. **Sentences: before or after the merge.** Today the sentences exist before
   steps 6 to 10, and a merge moves sentences from one paragraph to another.
   Whether the flow holds sentences from the start, or text that is cut into
   sentences once the merges are decided, changes what the merge compares.
   Settled by the merges on the flow (step 7, move 5): the flow holds sentences
   from the start, a sentence cut by a page break is put together by
   `FlowSentence.followed_by`, and the typographic rules read only the text and
   the page of a sentence.
3. **The annotators.** `ListAnnotationPass` writes the placements on the
   paragraphs. As a stage it returns a table of placements by block, which the
   writer reads. *To confirm*: what the annotators read of the leaves.
4. **The rules of the whole document** (step 13): which stage each belongs to.
5. **`MarkdownToDocument`** builds a model without going through the stages, and
   runs `ListAnnotationPass` too. Its entry in the pipeline has to be decided
   (a second producer of the Tree stage).
