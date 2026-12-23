# Design note: the semantic model and the positional reference

Item 3 of the plan. The stages of item 2 now build the document in one place
(`TreeBuilder.fill`, from a flow), and the numbering is one pass
(`Numbering.apply`). This note reads what is left that makes the model "know the
conversion", defines the positional reference as an object, and orders the work.
It decides nothing that the user has not decided; the open decisions are listed
at the end, with a recommendation each.

It was written from `Model.py`, `Numbering.py`, `Traces.py`,
`MarkdownToDocument.py` and the imports of `MarkdownWriter.py`, and, for the
consumers, from the docstrings of `jejune_chunk_splitters`
(`split_by_paragraphs.py`, `split_by_sentences.py`) and `find_chunk_by_position`
of `jejune_docs_server`. A statement marked *to confirm* has not been checked in
the code that it concerns. The public contract is
`docs/design_positional_referencing.md`: this note does not change it.

## What the model imports, and why

`Model.py` imports seven modules. Reading them shows the coupling is smaller than
the plan feared, and of three kinds:

- `NumberedListAnnotator` and `ImplicitListAnnotator`: the model holds a
  `NumberedListPlacement` on a paragraph and a table, an
  `ImplicitListPlacement` on a paragraph. Values defined next to the logic that
  fills them.
- `DroppedFootnoteMark` and `LineWrapper`: `Sentence.words_with_notes` writes
  the comment of a footnote mark, glued so that a line wrap never cuts it. A
  writing concern inside the model.
- `PageLayout`, `PagePlan`, `WritingSettings`: provenance and what the writer
  needs. Plain values: fine.

`Document.to_markdown` already lives in `Document.py`, outside `Model.py`: the
model does not write, but a sentence formats a comment. Nothing imports the
converter (the builder, the rules, the settings): item 2 removed that.

The two placements are the real import cost: `NumberedListAnnotator.py` and
`ImplicitListAnnotator.py` are heavy modules (declarations, geometry registry),
loaded to get two small dataclasses. Moving each placement (and its role enum)
to a module of its own makes `Model.py` import values only.

## The reference strings, and the numbers behind them

Four methods called `get_document_reference_long` build human readable strings
(`Sentence`, `Paragraph`, `Table`, `ChapterLevel`), plus a helper
`_get_document_reference_long_of_owned_level`. Their only callers are
`Traces.py` (the `--debug` printers of the books) and nothing else, in the package
or in the books. What they print is inconsistent:

- a sentence: `Source document: T, Chapter: C, paragraph number P, sentence
  number S on page X`, where `C` is the owner of the owner of the sentence: a
  paragraph held by a sub-chapter is said to be in the chapter, and the
  sub-chapter is not named;
- a paragraph: `Paragraph N of subchapter 'Name', page X (index page number P)`:
  `Paragraph N` against `paragraph number N`, and the owner is called a sub-chapter
  whatever it is;
- a chapter: `<label> N 'owner', page ...`; a table: `Table 'name' (page X)`, with
  no number.

None of them is parseable, and each takes its numbers from `Numbered._number`.

**Found while reading, and fixed**: `PrintDocument.paragraphs()` printed
`paragraph.text`, the scaffolding attribute that the last clean-up of item 2
deleted: a book run with `--debug` would have failed, and no test covered
`Traces.py`. It prints the text of the paragraph now (`get_markdown_text()`), and
`tests/test_traces.py` covers the two printers.

### The numbering today

`Numbered._number` is set by one pass, `Numbering.apply`, at the end of
`build_document` and of `MarkdownToDocument`; the tests call
`renumber_sublevels` by hand. The rule is the one of `renumber_sublevels`: **the
position, from 1, among all the sublevels of the holder, whatever their kind.**
So:

- a sentence is numbered within its paragraph;
- a paragraph, a table and a sub-chapter share one counter within their
  holder: a chapter that holds two paragraphs and then two sub-chapters numbers
  its sub-chapters 3 and 4, and a paragraph that follows a sub-chapter takes the
  next number of the same counter;
- the chapters are numbered among the chapters of the document.

The page markers and the converter notes are no element (item 2: `PagePlan`), they
take no number.

Downstream, the splitters number differently, by their docstrings: the header
hierarchy as `h1`/`h2`/`h3`, a `paragraph_number` that is **reset to 1 each time
any header changes**, a `sentence_number` from 1 within the paragraph; a blockquote
may be excluded and then takes no number. The docs server matches a chunk by the
**name** of the chapter (case insensitive), `paragraph` and `sentence`. The three
rules agree on the sentence and differ on the paragraph, the tables and the
sub-chapters. The plan decides that the converter's numbering is the contract and
that the graphs are rebuilt (item 5); it asks to measure it first.

## The target

### `PositionalReference`, the value

An immutable value, in a module of its own that imports nothing from the package
(so that it can move into a package of its own, and so that the splitters and the
docs server can import it):

- `levels`: the numbers of the chapter and of the sub-chapters down to the holder,
  as a tuple of integers from 1 (empty for the document itself);
- `paragraph` and `sentence`: optional integers from 1, so that one type names a
  sub-chapter, a paragraph or a sentence;
- `parent()` (a sentence's paragraph, a paragraph's holder), `is_ancestor_of`,
  `child_level(n)`, `child_paragraph(n)`, `child_sentence(n)`;
- equality, hash and ordering (reading order), no page, no title, no name;
- the canonical text form (`text`) and `parse(text)` as its inverse.

The page and the reader page are the provenance that already stands next to the
element (`PageLayout`), never part of the equality.

### The numbers, computed once

`Numbering.apply` stays the one pass, and computes the references instead of
integers: each element receives `reference` (a `PositionalReference`) in place
of `number` (`Numbered` becomes a holder of that one value, set by the pass and
by nothing else). The pass is a pure function of the final tree: it reads the
holder and the position, it never reads a number set earlier, so a stale number
cannot be written. `renumber_sublevels` and its calls in the tests disappear
(the helpers of the tests call `Numbering.apply`).

### The text form, the numbering rule

Two points that the constraints do not settle (see "To decide"): the rule that
counts (as today, or per kind), and the form of the text (it must be safe in a
URL path and in an html comment, parseable, and name a sentence, a paragraph and
a sub-chapter alike). With a shared counter the form has to tell a paragraph
from a sub-chapter: `3.2/5.1` (levels, then paragraph and sentence) says it by
position, and is one candidate.

### One formatter for the human readable strings

The four methods become one formatter over `(reference, provenance, titles)`,
in the place that uses it (`Traces.py`), and say the same thing for every kind:
the book, the path of names, the reference, the page. What the methods alone
justified is deleted with them: the `unknown` and `?` fallbacks, the "index
page number" wording, `_get_document_reference_long_of_owned_level`.

### `MarkdownToDocument`

It builds the same model by another way (pandoc AST, a document with a title, its
H2 headings as chapters, paragraphs directly under them: **no sub-chapters**, a
dummy layout) and calls `Numbering.apply`. "The same references for the same file"
holds as long as it calls the one pass, and the rule below holds for books with
sub-chapters only once it reads their headings (not in scope of this item). The
sentences are cut by NLTK there, as the converter does.

## The sub-steps

Each ends with `uv run --extra dev pytest`, the skill validate-converters (the
output is unchanged until item 4), and one commit by the user.

- **3a. `PositionalReference`**, alone: the value, the text form, `parse`, tests
  (a round trip, one case per kind, ordering, the parent). No caller yet.
- **3b. The pass computes references.** `Numbering.apply` sets `reference`; the
  integer number goes. A test compares, for the corpus, the references of every
  sentence with the integer numbers of today (same positions, so the same
  numbers): the golden check of the plan, taken before the form is frozen.
- **3c. The formatter replaces the four methods**; `Traces.py` uses it.
- **3d. The model imports values only**: the two placements and their roles move
  to modules of their own; `Sentence.words_with_notes` moves to the writer
  (`MarkdownWriter`), where `LineWrapper` and `DroppedFootnoteMark.comment_of`
  already belong.
- **3e. `MarkdownToDocument`** is checked against the one pass; its limit (no
  sub-chapters) is recorded, not changed.

## To decide

1. **The rule that counts.** As today (one counter for the sublevels of a holder,
   sub-chapters, paragraphs and tables together), or per kind (sub-chapters among
   sub-chapters, paragraphs and tables among the leaves of their holder). The
   first is the contract the plan names and what the model does; the second is
   closer to what a reader and the splitters call a paragraph number, and makes
   the number of a sub-chapter independent of the paragraphs that precede it.
   *Recommendation*: measure first. A tool of `metrology/` that reads the
   converted books and lists the holders where the two rules differ (a chapter
   with paragraphs before its first sub-chapter, a table among paragraphs); decide
   on that list, with the user, before 3b freezes anything.
2. **The text form.** Candidate `3.2/5.1` (levels, `/`, paragraph, `.`,
   sentence; a sub-chapter `3.2`, a paragraph `3.2/5`). To be settled with 1,
   since a per-kind rule would allow a simpler form.
3. **Tables.** Do they take a number (today: yes, as siblings), and may a
   reference name one? The plan says tables take a number and page breaks do not.
4. **Blockquotes, boxes, captions.** They are paragraphs of the model, hence
   numbered. The splitters may exclude blockquotes. A decision for the review of
   item 5, not for this item.
5. **`design_positional_referencing.md`** says the base "is to be settled": it has
   to say base 1 and the stability rule of the plan. It is a public contract: it
   needs the user's explicit go ahead.
