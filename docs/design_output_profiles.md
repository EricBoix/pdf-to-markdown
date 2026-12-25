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

### How the profiles are made, and the invariant

**The writer writes the annotated markdown, always; the other profiles are made
from it by one rule.** `Document.to_markdown(filepath, profile)` writes every
comment (`MarkdownWriter`), then `OutputProfile.strip` (the class
`CommentStripper`) takes away the comments that the profile does not hold. So
`clean` is the annotated file without its comments, and `markers` is the annotated
file without the other ones, by construction, and the position table that
`jejune_docs_server` derives (item 5) can rely on it.

It was not the first design. The writer first filtered the comments by profile,
and the check on the five PDF books showed that the three files then did not
differ by comments only:

- a book that wraps its lines wraps each text between two comments on its own, so
  the markers file and the clean file break their lines at other places;
- the layout of a marker depended on the other comments of its slot (a marker
  followed by a note stood at another column than a marker alone);
- a marker line between two lines of a paragraph, removed, leaves a line break
  where the clean file has a space, and cannot tell a space from a verse line end.

A rule applied to one file cannot reconcile files that were written by different
paths. Written once, stripped by one rule, they cannot differ.

The rule (`CommentStripper`), each case checked on the books:

- a comment inside a line goes with the space that precedes it (at the start of
  a line, with the one that follows it);
- a line that held comments and nothing else goes; when a blank line preceded it,
  that blank line goes too, unless a kept comment follows;
- the two lines of a paragraph that such a line parted are joined by a space,
  unless the second one starts something of its own (an item of a list, a header,
  a table row), or one of the two is a comment that the profile keeps.

What the derived files are, measured on the five PDF books: the same words and
the same paragraphs as the files that the filtering writer made. The line
structure differs from the old env-off output where a paragraph crosses a page
(the annotated file breaks the line at the page change, and the rule leaves it
broken or joins it by the cases above). The annotated file is today's, byte for
byte (the corpus validation).

## The work, in steps

Each step ends with `uv run --extra dev pytest` and the skill
validate-converters.

- **4a. The profiles in the package, no change of the annotated file.** DONE
  (2026-12-23). `OutputProfile`, `Document.to_markdown(filepath, profile)`,
  `CommentStripper`; the writer writes every comment and the profile is
  applied to what it wrote. The variable stays, read in one place, as the
  default profile (`annotated` when set, else `clean`), so that no converter,
  no test and no reference changes: the six converters are unchanged.
  `Document.knows_pages` and the `page_markers` boolean are gone;
  `DebugComments.only_if_enabled` stays for the converter of a book that uses
  it, until 4c.
- **4b. The reference comments.** DONE in the package (2026-12-25). The writer
  writes format D (`ReferenceComment`, which only puts the text of a
  `PositionalReference` in a comment and reads it back); the strip rule removes
  it from `clean` and `markers` with no new case. `Sentence` now calls
  `Referenced.__init__` (it had no `reference` before the numbering pass). The
  annotated reference of each book changes: the steward of each book regenerates
  its reference (never done from here). The corpus validation shows `changed` for
  every PDF book until then, which is the intended consequence.
- **4c. The converters choose a profile.** DONE for the package and the six PDF
  and markdown books (2026-12-25), not for `jejune_cli`. `main.py` of each book
  has `--profile` (default `annotated`) and names its file
  `<radical>_-_local_converter_<profile>.md`; `test_main.py` compares the
  annotated one, and the reference of each book was renamed (`git mv`) to
  `..._-_local_converter_annotated.md`, its content unchanged until the steward
  regenerates it. Here, the variable, `DebugComments` and `OutputProfile.default`
  are gone and `Document.to_markdown` requires its profile. The Sanitizer of The
  Mind Illuminated writes its note unconditionally (the profile strips it).
  Cleaned afterwards (same day): `manifest.yaml` of each book (`markdown_file`
  and `chunk_file` entries), the chunk files (`git mv`, content unchanged until
  regenerated), the Readmes of the books, and `jejune_cli`, where
  `--with-debug-comments` is replaced by `--profile` on `convert run` and
  `converters run` and the tests and validation have no such option. The
  variable `PDF_TO_MARKDOWN_DEBUG_COMMENTS` is not set any more.
- **4d. The catalog and the consumers.** DONE (2026-12-25), with `markdown_file`
  kept as the annotated file and one new optional field, `clean_markdown_file`
  (the choice that touches the fewest readers):
  - the five PDF books (not Rob Burbea, whose `markdown_file` is the original
    Markdown, not a converter output) name
    `result_data/<radical>_-_local_converter_clean.md`. That file is the annotated
    reference made by `OutputProfile.CLEAN.strip` (what the writer does), not
    regenerated by a converter run; a test of each book checks that it stays the
    annotated reference without its comments;
  - `jejune_cli`: the schema of the manifest and the template of the steward know
    the field (a file field: it is checked for existence);
  - `jejune_docs_server`: `/docs/{name}/markdown` serves the clean file when the
    manifest has one, else `markdown_file` as before; the new
    `/docs/{name}/markdown/annotated` serves `markdown_file`; the catalog entry
    has `has_clean_markdown`;
  - `jejune_markdown_browser` needed no edit: it reads the URL that the docs
    server gives it (`/docs/{name}/markdown`), which is now the clean file;
  - the splitters are unchanged: they read `markdown_file`, the annotated file.
    Their chunks now carry the reference comments inside the sentence text until
    item 5 reads them (see "To decide", 4).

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
