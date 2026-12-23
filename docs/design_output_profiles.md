# Design note: the output profiles of the Markdown

Item 4 of the plan. It replaces the free combination of switches by named
profiles of the Markdown (`clean`, `markers`, `annotated`), makes the reference
comments appear in the annotated one, and changes how a converter names its
files. It was written from `Document.py`, `MarkdownWriter.py`, `PagePlan.py`,
`DebugComments.py`, the manifest and `main.py` of a book, the catalog, and the
way `jejune_cli` and `jejune_docs_server` read the Markdown. A statement marked
*to confirm* has not been checked in the code that it concerns.

The Markdown stays the single pivot (`design_positional_referencing.md`). The
references exist since item 3 (`PositionalReference`, computed by
`Numbering.apply`); this item writes them.

## What there is today

- **Two modes, not a choice.** `Document.to_markdown(filepath, page_markers=None)`
  writes the comments of the page plan when `page_markers` is true, and `None`
  means "when the environment variable `PDF_TO_MARKDOWN_DEBUG_COMMENTS` is `1`
  and the document knows its pages". The same variable switches the other
  comments: the markdownlint guard of a heading (`MD026`) and the note of a
  numbered list that failed. So there is *off* (no comment) and *on* (every
  comment).
- **The comments, by kind**:
  - the page markers (`<!-- page reader=iv pdf=4 -->`), from the page plan;
  - the converter notes of the page plan: a page left out, what was dropped
    from a page (running header, rotated text), a section or a blockquote
    dropped;
  - the note of a dropped footnote mark, inline in a sentence;
  - the note `failing on ordered list`;
  - the markdownlint guard after a heading that ends with punctuation.
- **Who sets the variable.** Not the books: `jejune_cli` sets it in the
  `docker run` of a converter when asked (`with_debug_comments`), and the
  references of the books (`result_data/*_-_local_converter.md`) are written with
  it on. That is why the references hold markers and notes, and why
  `test_main_output_matches_reference` of each book passes only when run that way.
- **Who reads the Markdown, and how it is named.** Each book's `manifest.yaml`
  names one `markdown_file` (`result_data/<radical>_-_local_converter.md`) and the
  chunk files derived from it (the Sentences, Paragraphs and Headers "as
  LangChain document" JSON files, named after that Markdown file).
  `jejune_docs_server` serves the
  `markdown_file`; the splitters read it; the browser shows it. `catalog.yaml`
  lists documents (name, url), not files.

## The profiles

- `clean`: no comment. Structure and text only.
- `markers`: the page markers.
- `annotated`: the page markers, the references, the converter notes (the page
  plan notes, the dropped footnote marks, the failed numbered list) and the
  markdownlint guards.

`clean` and the annotated profile without references are today's *off* and
*on*, byte for byte (to confirm by the validation of the first step): the first
step changes no file of any book. `markers` is new: a left out page has no text,
so it writes nothing of it (its marker is not the page of an element).

The three differ only by html comments. That is a property to test, not to
assume (see "The invariant").

### The reference comments (format D)

- One comment per sentence, written **after** the sentence, glued to it by a
  single space as the page markers are: `It is calm. <!-- ref 3.2:5.1 -->`. After
  and not before: the comment then marks where the sentence ends, and the first
  sentence of a paragraph needs no special case.
- The text is the one of `PositionalReference` (`3.2:5.1`), written and parsed
  by that class only, as the page marker is by `PageMarker`.
- A sub-chapter is referenced after its heading line (as the markdownlint guard
  is), a table by a comment on its own line before it, a paragraph needs none
  (its first sentence tells it).
- Only the annotated profile writes them.

### The invariant

`clean` is the annotated file without its comments, and `markers` is the
annotated file without the other ones. The position table that
`jejune_docs_server` derives (item 5) relies on it. A comment inside a paragraph
that stands on a line of its own (a page marker) leaves a line break behind when
removed: the rule that removes a comment is therefore part of the contract, one
function (`OutputProfile.strip`, next to the writer), and a test writes every
book's document in the three profiles and checks that stripping the annotated
file gives the clean one and the markers one. Without that test the profiles are
three files that happen to look alike.

## The work, in steps

Each step ends with `uv run --extra dev pytest` and the skill
validate-converters.

- **4a. The profile in the package, no file changes.** `OutputProfile` (a value:
  which comments are written), `Document.to_markdown(filepath, profile)`; the
  writer asks the profile instead of `page_markers` and `DebugComments`;
  `PageComment` says whether it is a marker or a note (the profile `markers`
  needs it). The variable stays, read in one place, as the default profile
  (`annotated` when set, else `clean`), so that no converter, no test and no
  reference changes. The invariant test is written here, with `markers`.
- **4b. The reference comments.** The annotated profile writes format D. The
  annotated reference of each book changes: the steward of each book regenerates
  its reference (never done from here). The corpus validation shows `changed` for
  every book until then, which is the intended consequence.
- **4c. The converters choose a profile.** `main.py` of each book gets a
  `--profile` option and names its files `<radical>_-_local_converter_<profile>.md`;
  `test_main.py` compares the annotated one; the variable and `page_markers` go
  (`DebugComments` with them). `jejune_cli` replaces `with_debug_comments` by the
  profile. This is the breaking change, in the repositories of the books and of
  `jejune_cli`.
- **4d. The catalog and the consumers.** The manifest of each book holds two
  Markdown entries (annotated, clean) in place of `markdown_file`;
  `jejune_docs_server` serves each; the browser is pointed at the clean one; the
  splitters read the annotated one and the references in it (item 5).

## To decide

1. **The form of the reference comment.** `<!-- ref 3.2:5.1 -->`, after the
   sentence, as above. The word `ref`, and after rather than before, are the
   choices.
2. **Whether the variable stays during 4a to 4b.** Recommended: yes, as one
   default profile, removed in 4c with everything else, so that the books are
   adapted once.
3. **Who edits what in 4c and 4d.** The repositories of the books, `jejune_cli`,
   `jejune_docs_server`, `jejune_chunk_splitters` and the catalog each have a
   steward. From here, each edit needs the user's explicit go ahead, repository
   by repository (as for the book of Mastering in item 2).
4. **The chunk files.** Their names derive from the Markdown name. Once the
   splitters read the annotated file, the names of the `Sentences`, `Paragraphs`
   and `Headers` files, and the graphs built from them, follow (they are rebuilt
   anyway, see item 5).
5. **The markdownlint guards in `clean`.** `clean` has no comment, so a heading
   that ends with punctuation fails MD026 there. Acceptable (the clean file is
   for display), or the profile keeps the guard (then it is not "no comment"). It
   is recommended not to keep it: `clean` is for reading, not for linting.
