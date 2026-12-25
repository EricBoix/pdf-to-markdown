# Design contract: sentences are the atom, referenced by position

This document states a structural choice of the package. The downstream
repositories rely on it. Read it before changing the model, the Markdown
output or any numbering.

## The atom

The sentence is the smallest addressable unit of a converted book.
Paragraphs and sections are sets of sentences. They are also used
downstream, but they are always defined as sets of sentences.

## The positional reference

A sentence is referenced uniquely by its position, in the book:

```text
chapter . sub-chapter . section ... : paragraph . sentence
```

written, for example, `3.2:5.1` (sentence 1 of paragraph 5 of the sub-chapter 2
of chapter 3). The object that defines it is `PositionalReference`
(`pdf_to_markdown/PositionalReference.py`); nothing else defines, formats, parses
or counts a reference.

- A reference names a sub-chapter (`3.2`), a paragraph (`3.2:5`) or a sentence
  (`3.2:5.1`); the empty text names the document. The text is made of digits, `.`
  and `:` only: it is safe in a URL path and in an html comment. One reference
  has one text (no leading zero), and `parse` refuses any other.
- **Numbers start at 1**, and are counted per kind within the level that holds
  the element: the sub-chapters of a level among themselves; its paragraphs and
  its tables share one counter (a table takes a number and can be referenced);
  the sentences of a paragraph among themselves. Blockquotes, boxes and captions
  are paragraphs. Page markers and the comments of the converter are no element
  and take no number. A paragraph before the first sub-chapter of a level does
  not shift the number of that sub-chapter.
- The reference depends on the structure of the book only, not on the page layout
  of the PDF.
- Pages are provenance (where the sentence comes from in the PDF). They are data
  next to the reference and never replace it, nor take part in its equality.
- The numbers are computed once, by one pass over the finished document
  (`Numbering.apply`), never as a side effect of the passes that build it. A
  document read back from Markdown (`MarkdownToDocument`) is numbered by the same
  pass: the same structure gives the same references.
- **Stability.** A reference is stable for the same book converted again with the
  same rules. When a rule of the conversion changes, the doc-steward accepts or
  rejects the consequences (a change of the text, of the references, or both),
  possibly reverting the rule. The review artifact is the difference of the golden
  Markdown files, which shows the text and the references side by side. The
  object needs no stability mechanism of its own.

The annotated profile of the Markdown output writes the references as html
comments (`<!-- ref 3.2:5.1 -->`, see `ReferenceComment`): after each sentence,
after the header line of each sub-chapter, and on a line of its own before each
table; a paragraph has none, its first sentence tells it. The `clean` and
`markers` profiles are the same file without those comments (see
`design_output_profiles.md`). The reference is the one the converter wrote:
nothing downstream counts it again.

## Markdown is the pivot language

The Markdown output is a human-readable pivot language:

- It carries the structure (levels, paragraphs, sentences), so the positional
  references can be recomputed from it (`MarkdownToDocument`). The annotated
  profile also carries them as comments, and those are the valid ones: the
  reader reads every level, numbers the document with the one numbering
  (`Numbering.apply`, the same as the converter's) and asserts that it gives
  the references written in the file (`ReferenceDisagreement` otherwise).
- It can be rendered to a PDF, with loss (a new document made from the semantic
  content, not a round trip).
- It can be displayed with the referenced sentences highlighted.

## Consumers

- `jejune_chunk_splitters`: splits by headers, paragraphs or sentences
  (`split_by_headers.py`, `split_by_paragraphs.py`,
  `split_by_sentences.py`), and keeps the references: it reads them from the
  comments of the annotated Markdown and does not count them itself.
- `jejune_docs_server`: derives from the annotated and the clean Markdown where
  each reference stands in the clean one, and serves it
  (`/docs/{name}/references/{reference}/range`).
- `jejune_markdown_browser`: displays the clean Markdown and highlights
  referenced sentences, at the range that the docs server gives for a reference.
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
