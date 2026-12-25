# Implicit lists

A pdf document sets the items of a list with typography (a bullet, a number
followed by a parenthesis, a bold lead word) or with nothing at all (single
lines, a schedule). The converter writes them as tight markdown lists: no blank
line between two items, and a page marker standing between two items is
indented inside the list (a comment at the column of the items would end the
list).

The structural information of a book declares its lists in
`implicit_list_declarations`, one declaration per list, of six kinds. They
have in common:

- `warning_message`, the first argument: purely the beginning of the warnings
  and errors about the declaration (`"{warning_message}: the last item of this
  implicit list ... is not found"`). It has no other effect on the conversion.
- `page_range=(first, last)`, optional (not for `ImplicitListDeclaration`, whose
  pages are its range): the pages where the list is searched, as the keys of
  `pages_info` (the first page is 0), both included. A paragraph on a page
  outside of it is not looked at. Absent: the whole document.

## Items that start with a marker

`ImplicitListMarkerBasedDeclaration` lists the regular expressions that start
the items of a list, matched at the beginning of a paragraph:

```python
ImplicitListMarkerBasedDeclaration(
    warning_message="Jhana descriptions",
    marker_patterns=(r"\([A-Z]\) ",),
    page_range=(444, 446),
    indented_lines=True,
)
```

Other examples: `r"- "` (the bullet of the book, folded to a dash by a rule of
the book) and `r"\d+\) "` (items numbered with a parenthesis). The marker is
part of the text of the item and is written as it is, preceded by the bullet of
a markdown list unless it is a marker of markdown already (a dash, a number
and a parenthesis or a full stop): `(A) text` is written `- (A) text`.

`marker_form=(pattern, replacement)`, optional, gives the form in which the marker
is written in the markdown (a regular expression and its replacement, applied
once to the beginning of the text of an item). Use it for a marker that not every
reader of markdown knows as one: pandoc reads `1) text` as a list only with an
extension that also reads `l. text` as one, while CommonMark reads it as a list.
The book that numbers its items with a parenthesis writes them with a full stop:

```python
ImplicitListMarkerBasedDeclaration(
    warning_message="Bulleted and numbered lists",
    marker_patterns=(r"- ", r"\d+\) "),
    marker_form=(r"(\d+)\) ", r"\1. "),
)
```

`1) mindfulness` is then written `1. mindfulness`. The text of the item in the
model is not changed, nor the number of its sentences: only what is written.
The replacement must give a marker of markdown of the same width.

What bounds the list depends on `indented_lines`:

- `indented_lines=False` (the default): each paragraph that starts with a marker
  is an item, the paragraphs that follow are not part of it.
- `indented_lines=True`: the items are cut in several paragraphs, one per
  printed line (the label stands at the margin, the lines that follow are
  indented, a hanging indent). A run of paragraphs that the original document
  sets as one printed line each is a list from its first paragraph that starts
  with a marker; the paragraphs of the run that start with no marker go on with
  the item above them (see "Wrapped items").

## Items that start with nothing

A list whose items bear no marker cannot be told from running text: the book
declares it, from the beginning of its first item to the beginning of its last
item, with an `ImplicitListDeclaration`:

```python
ImplicitListDeclaration(
    warning_message="Morality character sheet",
    start_page_number=34,
    first_item_start="Kindness toward ourselves",
    end_page_number=34,
    last_item_start="Ability to pace ourselves",
)
```

- Every paragraph from the one that starts with `first_item_start` to the one
  that starts with `last_item_start` is an item, whatever the pages the list
  goes over. The converter writes a dash and a space before its text.
- A list declared within the span of another one is a nested list: its items are
  indented in the list that encloses them.
- A list whose last item is not found is left as paragraphs, and reported.
- A paragraph of the span that starts with a lowercase letter goes on with the
  item above it (see "Wrapped items").

## Items that the book enumerates

An `ImplicitListEnumeratedDeclaration` gives the beginnings of the text of the
items, in reading order, each one given once:

```python
ImplicitListEnumeratedDeclaration(
    warning_message="Unification process",
    item_start_texts=("Pacifying the mind began", "Complete pacification",
                      "Persistence of samatha"),
    page_range=(293, 296),
)
```

- The first beginning starts the list and the last one starts its last item,
  looked for in the pages of the `page_range`: no start or end text, no page.
- A paragraph of the list that starts with none of the beginnings goes on with
  the item above it, whatever its first letter (see "Wrapped items").
- The beginnings must tell their item apart from the paragraphs of running text
  of these pages, and from one another.

## Items that are glued in one paragraph

When nothing but a larger gap separates two items in the original document
(no marker, no indentation), the text extracted from the page holds them in one
paragraph. An `ImplicitListGluedItemsDeclaration` is an enumerated list (same
arguments) that cuts such paragraphs (the `ImplicitListItemArranger` does it): a
sentence of a paragraph of the list that starts with one of the beginnings
starts a paragraph of its own. The beginnings must be long enough to tell the
items apart from the sentences of the text. The paragraphs of the other
declarations are never cut, except those of a font based list that is not
indented.

```python
ImplicitListGluedItemsDeclaration(
    warning_message="Authors",
    item_start_texts=("Culadasa (John Yates, PhD)", "Matthew Immergut, PhD",
                      "Jeremy Graves"),
    page_range=(476, 477),
)
```

## Items that start with a lead word

A list whose items start with a word set in a font of their own (a bold "Goal:")
needs no span or enumeration, an `ImplicitListFontBasedDeclaration` gives the
names of the styles of the lead words: styles of the geometry of the book
(`GeometryDeclaration.styles`, a set of (base font name, size) pairs, the size
being `None` for any size), which the names tell apart from the other ones:

```python
ImplicitListFontBasedDeclaration(
    warning_message="Summaries of the Stages",
    item_start_styles=("lead_word_in_bold",),
    page_range=(33, 39),
)

# in the geometry of the book
GeometryDeclaration(
    styles={"lead_word_in_bold": frozenset({("MinionPro-Bold", None)})}
)
```

In the list an item is a paragraph that starts with a lead word. The others (the
wrapped lines) go on with the item above them. What bounds the list depends on
`indented_lines`:

- `indented_lines=True` (the default): the lines of the list are all indented (a
  hanging indent).
  - A paragraph that the original document sets as one printed line (the lines
    of such a list are all indented, whereas only the first line of a paragraph
    of running text is) is part of a block when it follows another one.
  - A block is a list from its first paragraph that starts with a lead word to
    its last one. The block ends at the first paragraph of running text, level
    or table: two lists on a page are two blocks.
- `indented_lines=False`: the indentation does not show in the text of the
  pages (the layout text indents the lines from the leftmost text of the page,
  here the list itself). The list goes from the first paragraph that starts with
  a lead word to the last one in the pages of the `page_range`. The paragraphs
  that hold several items are cut, as the glued items below: a sentence that
  starts with a lead word starts a paragraph of its own.

```python
ImplicitListFontBasedDeclaration(
    warning_message="Unification process",
    item_start_styles=("lead_word_in_bold_italics",),
    page_range=(293, 296),
    indented_lines=False,
)
```

The lead words are looked for among the fragments of that style on the page, not
at the place of the paragraph. A style that the geometry of the book does not
declare finds no item: it is reported when the document is built (its trap).

## Lettered lists nested in a numbered list

Markdown has no lettered list: an `ImplicitListLetteredDeclaration` gives the
pages where the items of a numbered list (1. 2. 3.) hold a nested list lettered
"a. ", "b. ", "c. ":

```python
ImplicitListLetteredDeclaration(
    warning_message="Lettered lists of the instructions",
    page_range=(51, 52),
)
```

- The lettered items are the paragraphs of these pages that start with the next
  letter of the list of the numbered item above them. Each lettered list is
  written as a list nested in that item, numbered from one: "a." is written
  "1.".
- The letters are a sequence of their own: the number that follows the letters
  of an item ("3." after "a." and "b.") is the next item of the outer list, not
  of the nested one.
- The lines of an item (a hanging indent cuts it in several paragraphs, in a
  box too) go on with the item above them, see "Wrapped items". A numbered
  paragraph ends the lettered list.
- A lettered paragraph with no numbered item above it, or out of the sequence of
  the letters, is left as it is.

## Wrapped items

A hanging indent cuts an item in several paragraphs, one per printed line. In a
list, a paragraph that is not an item goes on with the item above it (role
`CONTINUATION`). The `ImplicitListItemArranger` merges it into that item, without
its own indentation, once the paragraphs are final: the lines of the item are
then broken as the lines of a paragraph are (see `maximum_line_length`), and a
page marker inside the item stays inside the list. A paragraph that starts with
a lowercase letter right after the last item of a declared list goes on with it
too.

## Items that bear a marker of markdown

The marker that the converter writes before an item (a dash and a space) is not
added to an item of a declared list or of a block that starts with a marker of
markdown already (a number and a full stop or a parenthesis, a dash...):
`1. Procrastination` stays an item of an ordered list, and the lines that follow
are indented by the width of its marker.

## Page breaks

A paragraph that starts a page is never the end of the last item above it when
it starts with a marker or a lead word, when it starts the declared list or lies
within its span (unless it starts with a lowercase letter, an item cut by the
page break), and a paragraph that follows the last item of a declared list does
not continue it either (see `ParagraphMerger`).

## Limits

- Heuristic (see `ImplicitListAnnotator`): a paragraph that merely starts with
  a hyphen is taken for an item when the book declares the dash as a marker.
- An item that starts with a number and a full stop that is no marker (e.g.
  "2017. The year") is written without the marker added.
- A table or a sub-chapter between two items ends the list.
- A run of one-line paragraphs of running text that starts with a lead word is
  taken for a list: the font of the lead words must set nothing else within the
  pages of the `page_range`, which is the way to limit the risk.
- The layout text indents the lines relative to the leftmost text of the page: a
  list that is aligned the same on two pages may not be indented the same in
  the text of the pages, see `would_pymupdf_help.md`.
