# Implicit lists

A pdf document sets the items of a list with typography (a bullet, a number
followed by a parenthesis) or with nothing at all (single lines, a schedule).
The converter writes them as tight markdown lists: no blank line between two
items, and a page marker standing between two items is indented inside the list
(a comment at the column of the items would end the list).

## Items that start with a marker

The structural information of a book lists, in `list_item_marker_patterns`, the
regular expressions that start the items of its lists, matched at the beginning
of a paragraph. For example `r"- "` (the bullet of the book, folded to a dash by
a rule of the book) and `r"\d+\) "` (items numbered with a parenthesis). The
default declares none: no paragraph is taken for an item.

The marker is part of the text of the item and is written as it is.

## Items that start with nothing

A list whose items bear no marker cannot be told from running text: the book
declares it, from its first to its last item, with an `ImplicitListDeclaration`
returned by `implicit_list_declarations`:

```python
ImplicitListDeclaration(
    "Morality character sheet",
    start_page_number=34,
    start_text="Kindness toward ourselves",
    end_page_number=34,
    end_text="Ability to pace ourselves",
)
```

- The pages are the keys of `pages_info` (the first page is 0).
- Every paragraph from the one that starts with `start_text` to the one that
  starts with `end_text` is an item, whatever the pages the list goes over. The
  converter writes `- ` before its text.
- A list declared within the span of another one is a nested list: its items are
  indented in the list that encloses them.
- A list whose last item is not found is left as paragraphs, and reported.

## Items that start with a lead word

A list whose items start with a word set in a font of their own (a bold "Goal:")
and whose lines are all indented (a hanging indent) needs no declaration. The
book lists in `list_item_fonts` the base names of the fonts of the lead words
(without the prefix of a font subset), e.g. `("MinionPro-Bold",)`.

- A paragraph that the original document sets as one printed line (the lines of
  such a list are all indented, whereas only the first line of a paragraph of
  running text is) is part of a block when it follows another one.
- A block is a list from its first paragraph that starts with a lead word to its
  last one. The block ends at the first paragraph of running text, level or
  table: two lists on a page are two blocks.
- In the block an item is a paragraph that starts with a lead word. The others
  (the wrapped lines) go on with the item above them.
- A declaration may tell its items the same way, with `item_start_texts` or
  `item_start_fonts`; the beginnings of the items are looked for among the
  fragments of that font on the page, not at the place of the paragraph.

## Page breaks

A paragraph that starts a page is never the end of the last item above it when
it starts with a marker, when it starts the declared list or lies within its
span (unless it starts with a lowercase letter, an item cut by the page break),
and a paragraph that follows the last item of a declared list does not continue
it either (see `ParagraphMerger`).

## Limits

- Heuristic (see `ImplicitListAnnotator`): a paragraph that merely starts with
  a hyphen is taken for an item when the book declares the dash as a marker.
- A table or a sub-chapter between two items ends the list.
- A run of one-line paragraphs of running text that starts with a lead word is
  taken for a list: the font of the lead words must set nothing else within the
  blocks.
