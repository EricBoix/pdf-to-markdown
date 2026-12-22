from dataclasses import dataclass

from .PageLayout import PageLayout


@dataclass(frozen=True)
class TableBlock:
    """A table of the flow (see Flow): see Table."""

    id: int
    name: str
    caption: str | None
    has_column_headings: bool
    # The cell texts, row by row (a SpanningCellText is kept as it is)
    rows: tuple[tuple[str, ...], ...]
    page_layout: PageLayout | None
    # The depth of the level that holds the table: 0 for the document
    depth: int
