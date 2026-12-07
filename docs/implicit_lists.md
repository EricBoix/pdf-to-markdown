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
- The detection of the items by the font of their first word (a bold lead word)
  is not available yet.
