# Design note: the blocks are made without a tree

Move 7 of step 7 of item 2 (see `design_flow.md`, `design_stages.md`). Today the
levels are broken into a tree, `DocumentBuilder.build_document` reads that tree
as a flow (`FlowReader`), the passes work on the flow, and the tree is built
again (`TreeBuilder`). This move makes `LevelBreaker` produce the blocks
directly, so that no tree exists before the end. `FlowReader` then has no
caller left in the pipeline.

It was written from `LevelBreaker.py` (read in full), `DocumentBuilder.py`,
`DocumentBreaker.py` and `Model.py`. A statement marked *to confirm* has not
been checked in the code that it concerns.

The constraint stays the one of the item: the markdown of every book is the
same byte for byte.

## What the breaker does to the tree today

`LevelBreaker.break_into_sublevels` cuts the text of a level with the splitter
of its sublevels. For each cut it creates a sublevel, and the tree carries the
work in progress in four ways that a flow of blocks does not:

1. **The text stands on the level.** A sublevel is created empty, given its text
   (`append_text`), broken by the callback `break_level` (which calls a new
   `LevelBreaker` on it), then added to its parent. The text to break is read
   back from the level (`get_text_with_layout()` returns the level itself for a
   meso chapter, its pages for a top level chapter).
2. **The page of a level is fixed after its content.** `_set_page_of_level`
   gives the sublevel the page of its name, once the sublevel is broken (rule
   `LevelIsOnItsPrintedPage`); while it is broken its layout is the one of the
   text.
3. **The text that no name precedes goes on in the open level.**
   `_level_that_the_text_goes_on_in` reads the tree: the current level when the
   breaker created it, else the last sublevel of the level when it is a meso
   chapter. `continue_level` then breaks the text again with the splitter of
   that level and appends the result at the end of it.
4. **A name that ends a page is carried to the next text** (`_deeper_pending`,
   `_carried_name_layout`, `TextWithLayout.name_page_layout`): state of the
   breaker and values handed back to its caller, not read from the tree.

The paragraphs and tables are made at the leaves: `_handle_unbreakable_text`
creates the class of paragraph that the kind of the part says, gives it its
text, and the callback cuts it into sentences
(`DocumentBuilder.break_paragraph_into_sentences`: the tokenizer rule, the line
ends of the rule `VerseLineEndsAreKept`); a table is built from the registry
and its cells sanitized (`break_table`).

## What reading shows

- Everything the breaker reads from the tree is, at the moment it reads it, the
  end of what has been made: the open level is the last one made (3), and the
  layout of a level that is being broken is the layout of its text (2). A flat
  sequence of blocks, appended to in reading order, holds the same information.
- The only change made after the fact is the layout of a heading (2): in a
  sequence of frozen blocks, the heading is replaced by a copy.
- `paragraph.text` is scaffolding of this stage: the sentences are made from it
  at once, and no pass after it reads it (the `TreeBuilder` writes it back
  only to keep the old model whole). A `ParagraphBlock` has no text of its own.
- The values are comparable: `FlowReader.read(tree)` and the new flow are both
  `Flow`s, equal by value (ids, depths, kinds, sentences, layouts, line ends,
  pages). That makes the strongest test of the item possible, see below.

## The target

- **`LevelBreaker` writes blocks.** It is handed, instead of a
  `DocumentHierarchicalLevel`, the description of the level it breaks (name,
  depth, label, layout, the texts to break) and a *block sequence* to append to.
  It appends a `HeadingBlock` for each sublevel it finds, then what that sublevel
  holds, then `ParagraphBlock`s and `TableBlock`s at the leaves, each with the
  depth of the level that holds it.
- **The block sequence is a builder, private to the breaking** (a mutable list
  of frozen blocks and a few questions: the last direct child of a level, the
  chain of open levels). It is frozen into the `Flow` at the end, with the ids
  given in reading order. Pure functions over immutable values remain the rule
  for the passes; the breaking is the one stage that produces the values and
  needs a place to put them while it goes on.
- **The leaves are pure functions.** Cutting a part of text into a
  `ParagraphBlock` (kind, sentences, `is_one_printed_line`) and sanitizing a
  table into a `TableBlock` become functions of their input, tested alone.
- **The callbacks change shape, not number.** `break_level_callback` and
  `continue_callback` stay (the mutual recursion between the builder and the
  breaker is the algorithm: a level is broken by the level that follows it in the
  hierarchy of the book), but they take the level description and the sequence
  instead of a model object, and return what they return today (the carried
  name).
- **The top level chapters.** `DocumentBreaker` keeps its job (the pages of each
  chapter, the page notes, the dropped marks); `TopLevelChapter` as the holder
  of its pages is replaced by the values the breaker needs: the heading with its
  pages (`HeadingBlock.pages`, interim, see its comment: the page numbers alone
  are the target).

## How to move without changing a byte

Two paths run side by side before the old one is deleted, as for every pass of
the item:

1. The new path is written beside the old one. Unit scenarios build the same
   input twice, break it both ways, and compare
   `FlowReader.read(old document)` with the new flow, whole (not only the
   markdown).
2. In `build_document`, a temporary check makes both paths for each book and
   asserts that the two flows are equal. The corpus then compares the books
   one level deeper than the markdown does (the skill validate-converters stays
   the check of the output). The check is removed with the old path.
3. The old path (the tree breaking, `FlowReader` in the pipeline, the
   `break_*` handlers of `DocumentBuilder`) is deleted, the tests of
   `test_level_breaker*.py` (12 uses of `LevelBreaker`, to confirm) are ported
   to the blocks, the scenarios are frozen as explicit expectations.

## The sub-steps

Each ends with `uv run --extra dev pytest`, the skill validate-converters, and
one commit by the user.

- **7a. The leaves as pure functions.** `ParagraphBlock` from a part of text
  (kind, sentences, line ends, one printed line) and `TableBlock` from a table
  of the registry. The tree path calls them too (through `TreeBuilder`'s
  constructors of paragraphs, or a thin adapter), so that there is one
  definition of how a part becomes a block. Output unchanged.
- **7b. The breaker on blocks, beside the tree.** A new way of breaking, with the
  block sequence, the page fix-up and the carried names; the equality of the two
  flows, on the scenarios first, then on the books, as the temporary check of
  `build_document`.
- **7c. The switch.** The pipeline takes the flow of the new path;
  `FlowReader.read` no longer runs in `build_document`. The old path, the check
  and the model handlers are deleted; the tests are ported.
- **7d. The chapters' pages.** `DocumentBreaker` stops building `TopLevelChapter`
  objects (to confirm what else reads `Document.get_chapters()` between the
  breaking of the document and the end of the build, e.g. `PageNote`s, the
  dropped sections' pages).

## Risks, in the order they bite

1. **The carried names.** `_deeper_pending`, `_carried_name_layout` and the
   `name_page_layout` of the next text decide the page of a section whose title
   ends a page. They are state of the breaker, and survive unchanged; the
   scenarios of `test_level_breaker*.py` and the books that have such titles are
   the evidence. Hard to see in the markdown, visible in the flow equality
   (the layout of the heading).
2. **The open level.** "The last sublevel of the level when it is a meso
   chapter" must be answered by the sequence exactly as by the tree, for every
   depth of the book. The equality of the flows over the corpus tests it, the
   books of three levels (Mastering, The_Mind_Illuminated) most.
3. **Errors raised inside the recursion** (unknown table, empty text, a page
   without chapter): the same `ConverterError` at the same place, because the
   algorithm is not changed; the sequence replaces the tree, not the order of
   the calls.
4. **Size.** `LevelBreaker` is 446 lines and its tests are many: this is the
   biggest port of the item. Three separate commits (7a to 7c) keep each one
   reviewable.

## What is left to decide

1. **The builder of the sequence.** A class of its own (`BlockSequence`,
   proposed) with the questions above, against a list and functions in
   `LevelBreaker`. The first keeps `LevelBreaker` about the algorithm of the
   names, and gives the questions a test of their own.
2. **Where the level description lives.** A small frozen value (name, depth,
   label, layout) handed to the breaker, against reusing `HeadingBlock` itself
   (it already has all these fields, and the pages). The second is less code; it
   asks that a heading be valid before its id is given.
3. **`DocumentBreaker` and step 8.** 7d and step 8 (building leaves the
   constructor) touch the same places (`document.add_chapter`, `get_document`):
   do 7d first, and let step 8 find a document that is only filled at the end.

## What was done

- **7a** (2026-12-23): `BlockMaker`, the leaves as pure functions, used by the
  tree path too.
- **7b**: `BlockSequence`, `BlockBreaker` and `DocumentBlockBreaker` beside the
  tree path; a temporary check in `build_document` asserted that the two flows
  are equal on every book (all six passed, the three-level books among them);
  ten scenarios compared the two paths (trees, warnings).
- **7c**: the switch. `build_document` takes the flow from
  `DocumentBlockBreaker`; `LevelBreaker`, `LevelBreakingContext` and the
  `break_*` handlers of `DocumentBuilder` are deleted (`LevelBreaker.py` became
  `TextWithLayout.py`, which keeps the two small types that survive); the scenarios
  are explicit expectations in `tests/test_block_breaker.py`, the tests of
  `LevelBreaker` are ported (`test_level_breaker*.py`). Three warnings name a
  level by its label, name and depth instead of by an object.
- Decisions taken without a question put to the user (the user said
  "proceed"): the sequence is a class of its own (`BlockSequence`); the level
  handed to the breaker is the index of its heading in the sequence, no new
  value; 7d is not done yet (`DocumentBreaker` still builds `TopLevelChapter`
  objects that hold the pages).
- **After 7d and step 8: the vestigial code** (2026-12-23). `FlowReader`, which
  no code of the package called any more, became a test aid
  (`tests/fixtures/flow_reader.py`). Deleted as dead (no caller in the package or
  the books; their own tests went with them): in `Model.py`, `Sentence.append`
  (`FlowSentence.followed_by` replaced it), `DocumentHierarchicalLevel.merge`,
  `remove_sublevel`, `describe`, `describe_owner`, `leaves_in_reading_order`
  (the tests that need it have a helper in `tests/fixtures/outline.py`),
  `get_text_with_layout`, `set_name`, `append_text`, `has_page_number`,
  `get_first_sublevel_of_given_page`, `Document.get_chapter_name`, the aliases
  `remove_sentence`, `remove_chapter`, `renumber_chapters`, and the scaffolding
  attribute `text` of the levels; `PageBreakSeen.of` (the sentences of a page
  break are values: no copy), `FirstLineIndentationReader.declares_indent`, and
  the unused imports of `Model.py` and `Splitter.py`. The records of the sections
  and of the blockquotes are locals of `build_document`, no longer attributes.
  `LevelIsOnItsPrintedPage.contradicted_by` takes the two layouts, the version
  that took a level is gone.
