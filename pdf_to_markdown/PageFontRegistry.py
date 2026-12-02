from typing import Iterable


class PageFontRegistry:
    """Keeps the fonts of the text of the pages until the document is built.

    The text extracted from a page does not tell fonts. Where a rule needs them
    (the rules CaptionIsSetInACaptionFont and BoxIsATitledBlockInACaptionFont),
    the TextExtractor keeps for each page the fragments of its text with the name
    of their font (the text itself is left as it is), and the FontBlockMarker
    reads them when the text of a page reaches the splitter of paragraphs, after
    the chapters, the sub-chapters and the headings were found in it.
    """

    def __init__(self) -> None:
        self._fragments: dict[int, list[tuple[str | None, str]]] = {}
        # The size of each fragment (same order), when the page was read with them
        self._sizes: dict[int, list[float]] = {}

    def add(
        self,
        page_number: int,
        fragments: Iterable[tuple[str | None, str]],
        sizes: Iterable[float] | None = None,
    ) -> None:
        self._fragments[page_number] = list(fragments)
        if sizes is not None:
            self._sizes[page_number] = list(sizes)

    def get(self, page_number: int) -> list[tuple[str | None, str]]:
        return self._fragments.get(page_number, [])

    def get_sizes(self, page_number: int) -> list[float]:
        """The sizes of the fragments of the page, in the order of get()."""
        return self._sizes.get(page_number, [])
