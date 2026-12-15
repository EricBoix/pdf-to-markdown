from .AlignedPage import AlignedPage
from .PageGeometry import PageGeometry


class PageGeometryRegistry:
    """Keeps the geometry of the pages until the document is built.

    The TextExtractor reads the geometry of a page with the text of the page and
    aligns it with the lines of that text (see LineAligner): the lines of the text
    that found their geometry are annotated with it, the others keep their text
    alone. What reads the geometry later (the rules that look at fonts, sizes and
    positions) asks the registry for the geometry of the page, or for the aligned
    page when it needs the lines of the text.
    """

    def __init__(self) -> None:
        self._geometries: dict[int, PageGeometry] = {}
        self._aligned_pages: dict[int, AlignedPage] = {}

    def add(
        self, page_number: int, geometry: PageGeometry, aligned_page: AlignedPage
    ) -> None:
        self._geometries[page_number] = geometry
        self._aligned_pages[page_number] = aligned_page

    def get(self, page_number: int) -> AlignedPage | None:
        """The aligned page, None for a page whose geometry was not read."""
        return self._aligned_pages.get(page_number)

    def get_geometry(self, page_number: int) -> PageGeometry | None:
        """The geometry of the page, None for a page whose geometry was not read."""
        return self._geometries.get(page_number)
