# Design contract: sentences are the atom, referenced by position

This document states a structural choice of the package. The downstream
repositories rely on it. Read it before changing the model, the Markdown
output or any numbering.

## The atom

The sentence is the smallest addressable unit of a converted book.
Paragraphs and sections are sets of sentences. They are also used
downstream, but they are always defined as sets of sentences.

## The positional reference

A sentence is referenced uniquely by its position:

```text
book / chapter / sub-chapter / section / paragraph_number / sentence_number
```

- The reference depends on the structure of the book only, not on the page
  layout of the PDF.
- Pages are provenance (where the sentence comes from in the PDF). They are
  data next to the reference and never replace it.
- To be settled and then written here: whether the numbers start at 0 or 1,
  and whether a reference stays stable when a book is converted again after a
  rule change.

## Markdown is the pivot language

The Markdown output is a human-readable pivot language:

- It carries the structure (levels, paragraphs, sentences), so the positional
  references can be recomputed from it (`MarkdownToDocument`).
- It can be ported back to the PDF.
- It can be displayed with the referenced sentences highlighted.

## Consumers

- `jejune_chunk_splitters`: splits by headers, paragraphs or sentences
  (`split_by_headers.py`, `split_by_paragraphs.py`,
  `split_by_sentences.py`), and keeps the references.
- `jejune_markdown_browser`: displays the Markdown and highlights referenced
  sentences.
- The rest of the downstream chain: cites and retrieves sentences by
  reference.

## Rules for changes

- A change of the Markdown structure or of the numbering is a breaking change
  for every consumer above. It needs an explicit decision.
- A refactoring of the conversion (geometry, stages, rules) must produce the
  same references for the same book. A corpus comparison with golden Markdown
  is the way to check it.
- New information (page, bounding box, font) is added as provenance and does
  not alter the reference.
- The geometry is used as exact geometry: see `design_exact_geometry.md`.
