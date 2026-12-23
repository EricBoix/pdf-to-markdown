from dataclasses import dataclass
from typing import Protocol

from .PageLayout import PageLayout


class ContentWithLayout(Protocol):
    """Protocol for content with page layout."""

    text: str
    page_layout: PageLayout


@dataclass
class TextWithLayout:
    """Some text and the layout (the page) it comes from."""

    text: str
    page_layout: PageLayout
    # The page where the name that starts the text is printed, when the name was
    # carried over from the page before (see BlockBreaker.break_into_sublevels):
    # None when the text does not start with such a name.
    name_page_layout: PageLayout | None = None
