from abc import abstractmethod

from ..AlignedPage import AlignedPage
from ..GeometryDeclaration import GeometryDeclaration
from .TypoRule import TypoRule


class TypoRuleForGeometry(TypoRule):
    """A rule that rewrites the text of a page from its geometry: what the layout
    text does not tell (a raised mark, a size, a font, a place) and the spans of
    the page do.

    The geometry layer is exact and meaning-free (see docs/design_exact_geometry.md):
    it says that a fragment is raised and of a declared size, not that it is a
    footnote reference. A rule of this kind is the belief of the doc-steward that
    gives it a meaning and decides what the text does with it. It holds only when
    the document declares it, and can be turned off.

    The rules that the document holds are applied by TextExtractor.extract_all to
    the text of each page, once its geometry is read and aligned with the lines of
    the text, in the order in which they are registered.
    """

    kind = "geometry"

    @abstractmethod
    def apply_to_page(
        self,
        page_text: str,
        aligned_page: AlignedPage,
        geometry_declaration: GeometryDeclaration,
    ) -> str:
        """The text of the page rewritten. The aligned page is that of the text:
        its lines say where each line stands in it (AlignedLine.line_index) and
        carry the spans of the line. A line without geometry is left as it is. The
        geometry declaration is the one that holds for the page."""
        ...
