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

    def add(
        self, page_number: int, fragments: Iterable[tuple[str | None, str]]
    ) -> None:
        self._fragments[page_number] = list(fragments)

    def get(self, page_number: int) -> list[tuple[str | None, str]]:
        return self._fragments.get(page_number, [])
