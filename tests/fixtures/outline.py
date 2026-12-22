"""What a level holds, as plain values, for the tests that compare two trees."""

from pdf_to_markdown import Paragraph, Table


def _outline(level):
    """What a level holds, as plain values, down to the sentences."""
    outline = []
    for sublevel in level.get_sublevels() or []:
        if isinstance(sublevel, Table):
            outline.append(
                (
                    "Table",
                    sublevel.name,
                    sublevel.caption,
                    sublevel.has_column_headings,
                    sublevel.rows,
                    sublevel.page_layout,
                )
            )
        elif isinstance(sublevel, Paragraph):
            outline.append(
                (
                    type(sublevel).__name__,
                    sublevel.page_layout,
                    sublevel.is_one_printed_line,
                    [
                        (
                            sentence.text,
                            sentence.page_layout,
                            sentence.line_end_after_words,
                            sentence.dropped_footnote_marks,
                        )
                        for sentence in sublevel.get_sentences()
                    ],
                )
            )
        else:
            outline.append(
                (
                    type(sublevel).__name__,
                    sublevel.name,
                    sublevel.depth,
                    sublevel.label,
                    sublevel.page_layout,
                    _outline(sublevel),
                )
            )
    return outline
