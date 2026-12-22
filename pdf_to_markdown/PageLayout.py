from dataclasses import dataclass


@dataclass(frozen=True)
class PageLayout:
    """
    reader_page_number: str
        The page number as it appears to a human reader on the printed (or
        rendered by a pdf viewer) page. Note that, some pages might have roman
        numbering, some pages an integer and some pages may have no numbering
        at all (e.g. the cover or back-cover or some illustrative pages).

    page_number: int
        The index of the page in the pdf, from 0.

    A page layout is a plain value: it never changes and two layouts of the same
    page are equal, so that it is shared by whatever stands on the page and
    never copied.
    """

    reader_page_number: int | str
    page_number: int

    def __post_init__(self) -> None:
        if isinstance(self.reader_page_number, str):
            object.__setattr__(self, "page_number", int(self.page_number))
